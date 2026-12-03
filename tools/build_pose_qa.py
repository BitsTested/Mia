"""Build MIA's pose sheet, transparent motion atlases, and animated previews."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from recover_figure_study import HEIGHT, STANDING_HEADS, WIDTH, match_standing_skin, standing_portraits


CELL = (112, 176)
DETAIL_CELL = (448, 704)
PREVIEW_CELL = (224, 352)
ATLAS_COLUMNS = 4
SHOWER_HEADER = 32
SHOWER_PIXEL_SCALE = 2
# Warm stops sampled from the approved illustrated atlas review.
LOGICAL_SKIN_RAMP = ((71, 33, 26), (137, 67, 51), (227, 135, 65), (252, 182, 104), (248, 206, 139))
# Source ramps sampled from visible flesh and hair colors in the approved gym atlas.
GEN3_SKIN = ((119, 55, 44), (168, 83, 54), (193, 102, 75), (219, 126, 82),
             (240, 152, 80), (252, 182, 104), (248, 206, 139), (249, 235, 210))
GEN3_HAIR = ((32, 18, 25), (52, 26, 34), (82, 38, 37), (117, 51, 45),
             (137, 67, 51), (178, 95, 75), (219, 126, 82))
GEN3_INK = ((36, 21, 30), (82, 38, 37), (119, 55, 44))
LABELS = {"standing": "Standing / studio", "seated": "Seated / bench", "supine": "Supine / mat"}
BACKGROUND = "#24222f"
PREVIEWS = {
    "overview": "pixel-motion-preview.gif",
    "all_views": "pixel-motion-all-views.png",
    "shower": "shower-motion-preview.gif",
}


def composite(path, portrait, view, reference_anchor, render_anchor, lowered_alpha=None):
    with Image.open(path) as source:
        frame = source.convert("RGBA")
    scale = render_anchor["portrait_scale"]
    px, py = render_anchor["head"]
    bx, by = reference_anchor
    x, y = px - bx * scale, py - by * scale
    registered = frame.transform((WIDTH, HEIGHT), Image.Transform.AFFINE, (scale, 0, x, 0, scale, y),
                                 resample=Image.Resampling.BILINEAR)
    _, _, cut = STANDING_HEADS[view]
    head = match_standing_skin(np.array(portrait), np.asarray(registered), view, cut)
    head = Image.fromarray(head).transform(frame.size, Image.Transform.AFFINE,
                                          (1 / scale, 0, -x / scale, 0, 1 / scale, -y / scale),
                                          resample=Image.Resampling.BICUBIC)
    body = np.array(frame)
    rows, cols = np.ogrid[:frame.height, :frame.width]
    cutoff = cut * scale + y
    below = np.clip((rows - cutoff) / (8 * scale), 0, 1)
    cutout = abs(cols - px) <= 50 * scale
    arm_overlay = None
    if lowered_alpha is not None:
        # The lowered-arm render has the same head registration and camera.
        # Parts entering its empty space near the crown belong to moving limbs.
        moving_limb = (rows < cutoff + 8 * scale) & (lowered_alpha < 16) & (body[:, :, 3] > 0)
        cutout = cutout & ~moving_limb
        arm_overlay = body.copy()
        arm_overlay[:, :, 3] *= moving_limb
        body[:, :, 3] *= ~moving_limb
    body[:, :, 3] = (body[:, :, 3] * np.where(cutout, below, 1)).astype(np.uint8)
    result = Image.fromarray(body)
    result.alpha_composite(head)
    if arm_overlay is not None:
        result.alpha_composite(Image.fromarray(arm_overlay))
    return result


def turn_if_supine(frame, pose):
    return frame.transpose(Image.Transpose.ROTATE_270) if pose == "supine" else frame


def content_box(frames):
    boxes = [frame.getchannel("A").point(lambda a: 255 if a >= 96 else 0).getbbox() for frame in frames]
    if any(box is None for box in boxes):
        raise ValueError("Pose render has an empty silhouette")
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def render_sheet(source, output, study):
    font = ImageFont.load_default(size=16)
    sheet = Image.new("RGB", (5 * 296, 3 * 291 + 43), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 12), "MIA / POLYGONAL BODY AND RIG", font=font, fill="#e8dff0")
    poses = output / "views"
    poses.mkdir(exist_ok=True)
    rgba_bounds = {}
    for row, (pose, views) in enumerate(study["poses"].items()):
        y = row * 291 + 43
        for col, view in enumerate(views):
            stem = f"{pose}-{view}"
            with Image.open(source / "pose-source" / f"{stem}.png") as render:
                frame = render.convert("RGBA")
            frame = turn_if_supine(frame, pose)
            rgba_bounds[stem] = content_box([frame])
            frame.save(poses / f"{stem}.png")
            frame.thumbnail((288, 255), Image.Resampling.LANCZOS)
            col_x = col * 296
            sheet.paste(frame, (col_x + (296 - frame.width) // 2, y), frame)
            label = view.replace("-", " ")
            if col == 0:
                label = f"{pose.title()} · {label}"
            draw.text((col_x + 12, y + 260), label,
                      font=font, fill="#e8dff0")
    sheet.save(output / "3d-pose-contact-sheet.png")
    return rgba_bounds


def clean_alpha(frame):
    """Remove detached single pixels and pixel pairs while preserving attached tips."""
    alpha = frame.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    opaque = np.asarray(alpha) != 0
    height, width = opaque.shape
    padded = np.pad(opaque, 1)
    neighbors = np.zeros(opaque.shape, dtype=np.uint8)
    for y, x in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 2)):
        neighbors += padded[y:y + height, x:x + width]
    joined = Image.fromarray(np.where(opaque & (neighbors >= 2), 255, 0).astype(np.uint8))
    attached = np.asarray(joined.filter(ImageFilter.MaxFilter(3))) != 0
    return Image.fromarray(np.where(opaque & attached, 255, 0).astype(np.uint8))


def pixel_surface(frame, outline_width, logical=False):
    """Use the same matte pixel treatment for the portrait and the rendered body."""
    alpha = clean_alpha(frame)
    interior = alpha.filter(ImageFilter.MinFilter(3))
    color = frame.convert("RGB")
    smooth = color.filter(ImageFilter.MedianFilter(3))
    color = Image.composite(smooth, color, interior)
    inner = alpha.filter(ImageFilter.MinFilter(outline_width * 2 + 1))
    edge = (np.asarray(alpha) > 0) & (np.asarray(inner) == 0)
    surface = np.array(color)
    if logical:
        ink = np.asarray(alpha, dtype=bool)
        red, green, blue = surface.astype(np.float32).transpose(2, 0, 1)
        warm = ink & (red > 63) & (red - blue > 25) & (green - blue > 3)
        light = .25 * red[warm] + .60 * green[warm] + .15 * blue[warm]
        ramp = np.array(LOGICAL_SKIN_RAMP).T
        painted = np.stack([np.interp(light, (42, 81, 147, 188, 207), channel) for channel in ramp], axis=1)
        surface[warm] = np.rint(.55 * surface[warm] + .45 * painted).astype(np.uint8)
    surface[edge] = np.rint(surface[edge] * (.67, .61, .68)).astype(np.uint8)
    surface[~np.asarray(alpha, dtype=bool)] = 0
    result = Image.fromarray(surface)
    result.putalpha(alpha)
    return result


def make_pixel_frames(frame_groups, scale_by_pose, *, cell=CELL, colors=36, anchors=None):
    """Rasterize at a shared physical scale and project optional anchors into their cells."""
    bounds = {pose: content_box(frames) for pose, frames in frame_groups.items()}
    width_factor, height_factor = cell[0] / CELL[0], cell[1] / CELL[1]
    outline_width = max(1, round(width_factor * .5))
    bottom_margin = {
        key: 8 if (key[0] if isinstance(key, tuple) else key) == "standing" else 20
        for key in bounds
    }
    common_scale = min(
        min((cell[0] - 10 * width_factor) / (x1 - x0),
            (cell[1] - (bottom_margin[pose] + 6) * height_factor) / (y1 - y0))
        * scale_by_pose[pose]
        for pose, (x0, y0, x1, y1) in bounds.items()
    )
    rasterized = {}
    for pose, frames in frame_groups.items():
        x0, y0, x1, y1 = bounds[pose]
        scale = common_scale / scale_by_pose[pose]
        width, height = max(1, round((x1 - x0) * scale)), max(1, round((y1 - y0) * scale))
        baseline = cell[1] - round(bottom_margin[pose] * height_factor)
        placement = ((cell[0] - width) // 2, baseline - height)
        if anchors is not None and pose in anchors:
            x, y = anchors[pose]
            anchors[pose] = (round(placement[0] + (x - x0) * width / (x1 - x0)),
                             round(placement[1] + (y - y0) * height / (y1 - y0)))
        rasterized[pose] = []
        for frame in frames:
            cropped = frame.crop((x0, y0, x1, y1)).resize((width, height), Image.Resampling.LANCZOS)
            sprite = Image.new("RGBA", cell)
            sprite.alpha_composite(cropped, placement)
            rasterized[pose].append(pixel_surface(sprite, outline_width, logical=cell == CELL))
    visible = []
    for frames in rasterized.values():
        for frame in frames:
            rgba = np.array(frame)
            visible.append(rgba[rgba[:, :, 3] >= 128, :3])
    pixels = np.concatenate(visible)
    if not len(pixels):
        raise ValueError("Scaled pose frames have no opaque pixels")
    columns = min(128, len(pixels))
    padding = -len(pixels) % columns
    if padding:
        pixels = np.concatenate((pixels, pixels[:padding]))
    swatch = Image.fromarray(pixels.reshape((-1, columns, 3))).quantize(colors=colors)
    groups = {}
    for pose, frames in rasterized.items():
        groups[pose] = []
        for frame in frames:
            palette = frame.convert("RGB").quantize(palette=swatch, dither=Image.Dither.NONE).convert("RGBA")
            palette.putalpha(frame.getchannel("A"))
            groups[pose].append(palette)
    return groups


def display_cell(frame, pose, bounds):
    board = Image.new("RGBA", frame.size, BACKGROUND)
    draw = ImageDraw.Draw(board)
    left, top, right, bottom = bounds
    scale = frame.width // CELL[0]
    ground = min(bottom + 2 * scale, frame.height - 3 * scale)
    draw.line((5 * scale, ground, frame.width - 5 * scale, ground), fill="#797188", width=scale)
    if pose == "seated":
        seat = max(ground - 24 * scale, 0)
        draw.rectangle((32 * scale, seat, 80 * scale, seat + 4 * scale), fill="#74617d")
        draw.line((36 * scale, seat, 36 * scale, ground), fill="#584c64", width=3 * scale)
        draw.line((76 * scale, seat, 76 * scale, ground), fill="#584c64", width=3 * scale)
    elif pose == "supine":
        draw.rounded_rectangle((max(2, left - 4 * scale), max(2, top - 4 * scale),
                                min(frame.width - 3, right + 4 * scale),
                                min(frame.height - 3, bottom + 4 * scale)),
                               radius=4 * scale, fill="#493b55")
    board.alpha_composite(frame)
    return board.convert("RGB")


def load_motion(source, study, heads):
    frames, scales, fixtures = {}, {}, {}
    for pose, views in study["pixel"].items():
        for view, metadata in views.items():
            key = (pose, view)
            if not metadata:
                raise ValueError(f"{pose}-{view} has no motion anchors")
            stem = source / "pixel-source" / f"{pose}-{view}"
            lowered_alpha = None
            if pose == "shower":
                with Image.open(stem.with_name(f"{stem.name}-00.png")) as neutral:
                    lowered_alpha = np.asarray(neutral.getchannel("A").filter(ImageFilter.MaxFilter(3)))
                fixtures[key] = tuple(metadata[0]["fixture"])
                if not np.allclose([anchor["fixture"] for anchor in metadata], fixtures[key], atol=.5, rtol=0):
                    raise ValueError(f"{pose}-{view} must use a stationary fixture")
            frames[key] = [
                turn_if_supine(composite(stem.with_name(f"{stem.name}-{index:02d}.png"),
                                          heads[view], view, study["source_head"][view], anchor,
                                          lowered_alpha), pose)
                for index, anchor in enumerate(metadata)
            ]
            scales[key] = metadata[0]["portrait_scale"]
    return frames, scales, fixtures


def write_atlas(path, frames):
    width, height = frames[0].size
    rows = (len(frames) + ATLAS_COLUMNS - 1) // ATLAS_COLUMNS
    atlas = Image.new("RGBA", (ATLAS_COLUMNS * width, rows * height))
    cells = []
    for index, frame in enumerate(frames):
        row, col = divmod(index, ATLAS_COLUMNS)
        x, y = col * width, row * height
        atlas.paste(frame, (x, y))
        cells.append((x, y, width, height))
    atlas.save(path)
    return cells


def save_animation(path, frames, timing):
    if path.suffix == ".gif":
        if any(ms % 10 for ms in timing):
            raise ValueError("GIF previews require frame timing in 10 ms increments")
        options = {"disposal": 2, "optimize": False}
    else:
        options = {"disposal": 0, "blend": 0}
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=timing, loop=0, **options)


def overview_frames(cells, poses, count, all_views=False):
    width, height = PREVIEW_CELL
    layout = [
        [key for key in cells if key[0] == pose and (all_views or key[1] == "front")]
        for pose in poses
    ]
    if not all_views:
        layout = [[row[0] for row in layout]]
    bounds = {key: content_box(cells[key]) for row in layout for key in row}
    gutter = 8
    heading = 28
    stride_x = width + gutter
    viewports = [(max(0, min(bounds[key][1] for key in row) - 12),
                  min(height, max(bounds[key][3] for key in row) + 12)) for row in layout]
    size = (max(map(len, layout)) * stride_x + gutter,
            gutter + sum(bottom - top + heading + gutter for top, bottom in viewports))
    font = ImageFont.load_default(size=16)
    for i in range(count):
        board = Image.new("RGB", size, BACKGROUND)
        draw = ImageDraw.Draw(board)
        y = gutter
        for row, (top, bottom) in zip(layout, viewports):
            for x, (pose, view) in enumerate(row):
                left = gutter + stride_x * x
                angle = view.replace("three-quarter-", "3/4 ")
                label = LABELS[pose] if not all_views else f"{pose.title()} / {angle}"
                draw.text((left + 4, y + 3), label, font=font, fill="#e8dff0")
                cell = display_cell(cells[pose, view][i], pose, bounds[pose, view])
                board.paste(cell.crop((0, top, width, bottom)), (left, y + heading))
            y += bottom - top + heading + gutter
        yield board


def paint_gen3_actor(frame, *, outline_width=1):
    """Map a warm figure render to the approved atlas's light and ink clusters."""
    pixels = np.array(frame)
    red, green, blue = pixels[:, :, :3].astype(np.float32).transpose(2, 0, 1)
    opaque = pixels[:, :, 3] > 0
    light = .25 * red + .60 * green + .15 * blue
    skin = opaque & (red > 104) & (red - blue > 26) & (green - blue > 11)
    brown = opaque & ~skin & (red >= blue + 5) & (light < 141)
    for material, steps, ramp in (
        (skin, (72, 85, 99, 114, 129, 141, 156), GEN3_SKIN),
        (brown, (22, 34, 47, 61, 80, 110), GEN3_HAIR),
    ):
        bands = np.searchsorted(steps, light).astype(np.uint8)
        # Smooth isolated shade changes inside each material, never across its edges.
        same_material = Image.fromarray(np.where(material, 255, 0).astype(np.uint8))
        interior = np.asarray(same_material.filter(ImageFilter.MinFilter(3))) > 0
        median = np.asarray(Image.fromarray(bands).filter(ImageFilter.MedianFilter(3)))
        bands[interior] = median[interior]
        pixels[material, :3] = np.asarray(ramp, dtype=np.uint8)[bands[material]]
    inner = frame.getchannel("A").filter(ImageFilter.MinFilter(outline_width * 2 + 1))
    edge = opaque & (np.asarray(inner) == 0) & (skin | brown)
    ink = np.where(light < 70, 0, np.where(light < 131, 1, 2))
    pixels[edge, :3] = np.asarray(GEN3_INK, dtype=np.uint8)[ink[edge]]
    return Image.fromarray(pixels)


def shower_frame(frame, fixture, bottom, spout_x, index, count):
    width, height = frame.size
    valve_x, valve_y = (point // SHOWER_PIXEL_SCALE for point in fixture)
    spout_x //= SHOWER_PIXEL_SCALE
    bottom //= SHOWER_PIXEL_SCALE
    tile_left, tile_top, tile_right, tile_bottom = 4, 18, 107, min(CELL[1] - 3, bottom + 8)
    board = Image.new("RGBA", CELL, "#28232f")
    draw = ImageDraw.Draw(board)
    draw.rounded_rectangle((tile_left, tile_top, tile_right, tile_bottom), radius=4, fill="#484252",
                           outline="#201723")
    wall_end = tile_bottom - 14
    tile_colors = ("#535565", "#595b6b", "#606477", "#686d7d")
    for row, y in enumerate(range(tile_top + 4, wall_end, 13)):
        for col, x in enumerate(range(tile_left + 3, tile_right - 2, 17)):
            # One muted glaze per tile, with a small group of lit tiles below the lamp.
            glaze = 1 + int((row * 11 + col * 7) % 5 > 2)
            if row < 3 and 1 <= col <= 3:
                glaze += 1
            x_end, y_end = min(x + 15, tile_right - 3), min(y + 11, wall_end - 1)
            draw.rectangle((x, y, x_end, y_end), fill=tile_colors[glaze])
            draw.line((x + 1, y, x_end, y), fill=tile_colors[min(glaze + 1, 3)])
            draw.line((x, y_end, x_end, y_end), fill="#4b4a5d")
    draw.polygon(((tile_left + 3, wall_end), (tile_right - 3, wall_end),
                  (tile_right - 2, tile_bottom - 3), (tile_left + 2, tile_bottom - 3)), fill="#494457")
    draw.line((tile_left + 4, wall_end, tile_right - 4, wall_end), fill="#87818b")
    draw.line((tile_left + 6, tile_bottom - 3, tile_right - 6, tile_bottom - 3), fill="#655767")
    draw.line((tile_left + 2, tile_top + 3, tile_left + 2, tile_bottom - 4), fill="#76687b")
    draw.line((tile_left + 4, tile_top + 2, tile_right - 4, tile_top + 2), fill="#a4979f")
    pipe_x = min(tile_right - 6, max(tile_left + 7, valve_x))
    spout_y = tile_top + 9
    draw.line((pipe_x, valve_y, pipe_x, spout_y, spout_x, spout_y), fill="#241c2d", width=4)
    draw.line((pipe_x - 1, valve_y, pipe_x - 1, spout_y - 1, spout_x, spout_y - 1), fill="#aca2b2")
    draw.rounded_rectangle((spout_x - 6, spout_y - 3, spout_x + 6, spout_y + 2), radius=2,
                           fill="#8b8195", outline="#2d2435")
    draw.line((spout_x - 4, spout_y - 2, spout_x + 4, spout_y - 2), fill="#d3bcc6")
    draw.ellipse((valve_x - 3, valve_y - 3, valve_x + 3, valve_y + 3),
                 fill="#837789", outline="#302638")
    draw.point(((valve_x, valve_y - 1), (valve_x - 1, valve_y)), fill="#e0c2bf")
    board.alpha_composite(frame.resize(CELL, Image.Resampling.NEAREST))
    if .20 <= index / count < .85:
        water = Image.new("RGBA", CELL)
        drops = ImageDraw.Draw(water)
        for n in range(24):
            y = spout_y + 4 + (n * 19 + index * 7) % max(1, wall_end - spout_y - 9)
            x = spout_x + (n * 11 % 38 - 19) * (y - spout_y) // max(1, wall_end - spout_y)
            drops.line((x, y, x, y + 1 + n % 3), fill=(191, 191, 211, 64 + 12 * (n % 3)))
        board.alpha_composite(water)
    preview = Image.new("RGB", (width, height + SHOWER_HEADER), BACKGROUND)
    preview.paste(board.convert("RGB").resize((width, height), Image.Resampling.NEAREST), (0, SHOWER_HEADER))
    ImageDraw.Draw(preview).text((12, 8), "Shower / 3/4 front",
                                 font=ImageFont.load_default(size=16), fill="#e8dff0")
    return preview


def write_motion(source, output, study, heads):
    frames, scales, fixtures = load_motion(source, study, heads)
    logical_fixtures = fixtures.copy()
    logical = make_pixel_frames(frames, scales, anchors=logical_fixtures)
    detail = make_pixel_frames(frames, scales, cell=DETAIL_CELL, colors=56, anchors=fixtures)
    for groups, line_width in ((logical, 1), (detail, 3)):
        for key in groups:
            if key[0] == "shower":
                groups[key] = [paint_gen3_actor(frame, outline_width=line_width) for frame in groups[key]]
    pixel_folder, atlas_folder = output / "pixel", output / "atlases"
    pixel_folder.mkdir(exist_ok=True)
    atlas_folder.mkdir(exist_ok=True)
    motion = {}
    for pose, views in study["pixel"].items():
        view = "front" if "front" in views else next(iter(views))
        count = len(views[view])
        paths = []
        for i, frame in enumerate(logical[pose, view]):
            path = pixel_folder / f"{pose}-{i:02d}.png"
            frame.save(path)
            paths.append(path.name)
        angles = {}
        for angle, metadata in views.items():
            if len(metadata) != count:
                raise ValueError(f"Angles for {pose} must share the same frame count")
            atlases = {}
            for label, group in (("logical", logical), ("detail", detail)):
                path = atlas_folder / f"{pose}-{angle}-{label}.png"
                atlases[f"{label}_atlas"] = path.relative_to(output).as_posix()
                atlases[f"{label}_cells_xywh"] = write_atlas(path, group[pose, angle])
            angles[angle] = atlases
        motion[pose] = {"frames": paths, "duration_ms": [study["duration_ms"][pose]] * count,
                        "preview_view": view, "views": angles}
    del frames
    preview_cells = {}
    for key, stack in detail.items():
        preview_cells[key] = []
        for frame in stack:
            cell = frame.resize(PREVIEW_CELL, Image.Resampling.NEAREST)
            cell.putalpha(clean_alpha(cell))
            preview_cells[key].append(cell)
    del detail
    poses = tuple(LABELS)
    timing = motion[poses[0]]["duration_ms"]
    if any(motion[pose]["duration_ms"] != timing for pose in poses[1:]):
        raise ValueError("Combined previews require matching standing, seated, and supine timing")
    for key, all_views in (("overview", False), ("all_views", True)):
        preview = list(overview_frames(preview_cells, poses, len(timing), all_views=all_views))
        save_animation(output / PREVIEWS[key], preview, timing)
    if "shower" in motion:
        shower = motion["shower"]
        key = ("shower", shower["preview_view"])
        shower_cells = [cell.resize(PREVIEW_CELL, Image.Resampling.NEAREST) for cell in logical[key]]
        bottom = content_box(shower_cells)[3]
        left, _, right, _ = content_box(shower_cells[:1])
        spout_x = (left + right) // 2
        fixture = tuple(point * SHOWER_PIXEL_SCALE for point in logical_fixtures[key])
        frames = [
            shower_frame(frame, fixture, bottom, spout_x, i, len(shower_cells))
            for i, frame in enumerate(shower_cells)
        ]
        save_animation(output / PREVIEWS["shower"], frames, shower["duration_ms"])
        shower["detail_fixture_xy"] = fixtures[key]
        shower["logical_fixture_xy"] = logical_fixtures[key]
        shower["preview_fixture_xy"] = fixture
        shower["preview_content_origin_xy"] = (0, SHOWER_HEADER)
        shower["preview_cell_size"] = CELL
    return motion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("render_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    study = json.loads((args.render_directory / "view-anchors.json").read_text())
    heads = standing_portraits()
    bounds = render_sheet(args.render_directory, output, study)
    motion = write_motion(args.render_directory, output, study, heads)
    (output / "pose-manifest.json").write_text(json.dumps({
        "status": "art review",
        "pose_frames": study["pose_frames"],
        "views": bounds,
        "geometry": study["anatomy"],
        "mesh_qa": study["mesh_qa"],
        "motion_mesh_qa": study.get("motion_mesh_qa", {}),
        "logical_size": CELL,
        "detail_size": DETAIL_CELL,
        "preview_size": PREVIEW_CELL,
        "previews": {key: path for key, path in PREVIEWS.items() if key != "shower" or "shower" in motion},
        "motion": motion,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
