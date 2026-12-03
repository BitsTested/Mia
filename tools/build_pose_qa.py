"""Build the MIA pose sheet and transparent 112 x 176 motion review cells."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from recover_figure_study import HEIGHT, STANDING_HEADS, WIDTH, match_standing_skin, standing_portraits


CELL = (112, 176)
DURATIONS = (120, 105, 105, 145, 105, 105)
LABELS = {"standing": "Standing · studio", "seated": "Seated · bench", "supine": "Supine · mat"}
BACKGROUND = "#24222f"


def composite(path, portrait, view, reference_anchor, render_anchor):
    frame = Image.open(path).convert("RGBA")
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
    below = np.clip((rows - (cut * scale + y)) / (8 * scale), 0, 1)
    body[:, :, 3] = (body[:, :, 3] * np.where(abs(cols - px) <= 50 * scale, below, 1)).astype(np.uint8)
    result = Image.fromarray(body)
    result.alpha_composite(head)
    return result


def turn_if_supine(frame, pose):
    return frame.transpose(Image.Transpose.ROTATE_270) if pose == "supine" else frame


def content_box(frames):
    boxes = [frame.getchannel("A").point(lambda a: 255 if a >= 96 else 0).getbbox() for frame in frames]
    if any(box is None for box in boxes):
        raise ValueError("Pose render has an empty silhouette")
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def render_sheet(source, output, study, heads):
    font = ImageFont.load_default(size=16)
    sheet = Image.new("RGB", (5 * 296, 3 * 291 + 43), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 12), "MIA   /   ORIGINAL FIGURE RIG   /   POSE REVIEW", font=font, fill="#e8dff0")
    poses = output / "views"
    poses.mkdir(exist_ok=True)
    rgba_bounds = {}
    for row, (pose, views) in enumerate(study["poses"].items()):
        y = row * 291 + 43
        for col, (view, anchor) in enumerate(views.items()):
            stem = f"{pose}-{view}"
            frame = composite(source / "pose-source" / f"{stem}.png", heads[view], view,
                              study["source_head"][view], anchor)
            frame = turn_if_supine(frame, pose)
            rgba_bounds[stem] = content_box([frame])
            frame.save(poses / f"{stem}.png")
            frame.thumbnail((288, 255), Image.Resampling.LANCZOS)
            col_x = col * 296
            sheet.paste(frame, (col_x + (296 - frame.width) // 2, y), frame)
            label = f"{pose.title()} · front" if col == 0 else view.replace("-", " ")
            draw.text((col_x + 12, y + 260), label,
                      font=font, fill="#e8dff0")
    sheet.save(output / "3d-pose-contact-sheet.png")
    return rgba_bounds


def make_pixel_frames(frame_groups, scale_by_pose):
    bounds = {pose: content_box(frames) for pose, frames in frame_groups.items()}
    common_scale = min(
        min((CELL[0] - 10) / (x1 - x0), (CELL[1] - 14) / (y1 - y0)) * scale_by_pose[pose]
        for pose, (x0, y0, x1, y1) in bounds.items()
    )
    rasterized = {}
    for pose, frames in frame_groups.items():
        x0, y0, x1, y1 = bounds[pose]
        scale = common_scale / scale_by_pose[pose]
        width, height = round((x1 - x0) * scale), round((y1 - y0) * scale)
        baseline = CELL[1] - 8 if pose == "standing" else CELL[1] - 20
        placement = ((CELL[0] - width) // 2, baseline - height)
        rasterized[pose] = []
        for frame in frames:
            cropped = frame.crop((x0, y0, x1, y1)).resize((width, height), Image.Resampling.LANCZOS)
            cell = Image.new("RGBA", CELL)
            cell.alpha_composite(cropped, placement)
            rasterized[pose].append(cell)
    visible = []
    for frames in rasterized.values():
        for frame in frames:
            rgba = np.array(frame)
            visible.append(rgba[rgba[:, :, 3] >= 128, :3])
    colors = np.concatenate(visible).astype(np.uint8)
    swatch = Image.fromarray(colors[:len(colors) // 128 * 128].reshape((-1, 128, 3))).quantize(colors=36)
    groups = {}
    for pose, frames in rasterized.items():
        groups[pose] = []
        for frame in frames:
            palette = frame.convert("RGB").quantize(palette=swatch, dither=Image.Dither.NONE).convert("RGBA")
            palette.putalpha(frame.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
            groups[pose].append(palette)
    return groups


def display_cell(frame, pose):
    board = Image.new("RGBA", CELL, BACKGROUND)
    draw = ImageDraw.Draw(board)
    left, top, right, bottom = content_box([frame])
    ground = min(bottom + 2, CELL[1] - 3)
    draw.line((5, ground, 107, ground), fill="#797188")
    if pose == "seated":
        seat = max(ground - 24, 0)
        draw.rectangle((32, seat, 80, seat + 4), fill="#74617d")
        draw.line((36, seat, 36, ground), fill="#584c64", width=3)
        draw.line((76, seat, 76, ground), fill="#584c64", width=3)
    elif pose == "supine":
        draw.rounded_rectangle((max(2,left-4), max(2,top-4), min(109,right+4), min(173,bottom+4)),
                               radius=4, fill="#493b55")
    board.alpha_composite(frame)
    return board.convert("RGB")


def write_motion(source, output, study, heads):
    frame_groups, scales = {}, {}
    for pose, metadata in study["pixel"].items():
        frame_groups[pose] = [
            turn_if_supine(composite(source / "pixel-source" / f"{pose}-{index:02d}.png", heads["front"],
                                      "front", study["source_head"]["front"], anchor), pose)
            for index, anchor in enumerate(metadata)
        ]
        scales[pose] = metadata[0]["portrait_scale"]
    groups = make_pixel_frames(frame_groups, scales)
    pixel_folder = output / "pixel"
    pixel_folder.mkdir(exist_ok=True)
    motion = {}
    for pose, frames in groups.items():
        filenames = []
        for index, frame in enumerate(frames):
            name = f"{pose}-{index:02d}.png"
            frame.save(pixel_folder / name)
            filenames.append(name)
        motion[pose] = {"frames": filenames, "duration_ms": DURATIONS}
    preview = []
    for i in range(len(DURATIONS)):
        strip = Image.new("RGB", (CELL[0] * 3, CELL[1] + 14), BACKGROUND)
        title = ImageDraw.Draw(strip)
        for j, (pose, frames) in enumerate(groups.items()):
            strip.paste(display_cell(frames[i], pose), (j * CELL[0], 12))
            title.text((j * CELL[0] + 6, 1), LABELS[pose], fill="white")
        preview.append(strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST))
    preview[0].save(output / "pixel-motion-preview.gif", save_all=True, append_images=preview[1:],
                    duration=DURATIONS, loop=0, disposal=2, optimize=False)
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
    bounds = render_sheet(args.render_directory, output, study, heads)
    motion = write_motion(args.render_directory, output, study, heads)
    (output / "pose-manifest.json").write_text(json.dumps({
        "status": "art review",
        "pose_frames": study["pose_frames"],
        "views": bounds,
        "geometry": study["anatomy"],
        "mesh_qa": study["mesh_qa"],
        "logical_size": CELL,
        "motion": motion,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
