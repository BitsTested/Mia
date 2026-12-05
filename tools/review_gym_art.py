"""Export labeled 0.8.2-dev contact sheets and GIFs from the shipped art."""
import argparse
from hashlib import sha256
from math import cos, sin, tau
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import (ACTIVITIES, CLIPS, DIRECTIONS, EXERCISE_ASSET, EXERCISE_INDEX, EXERCISE_REVIEW_ASSET,
                           EXERCISE_REVIEW_SHA256, GBA_INDEX, GBA_REGISTERED_ASSET,
                           GBA_REGISTERED_INDEX, GBA_REGISTERED_SHA256, GBA_RUNTIME_ASSET,
                           HEIGHT, REGISTERED_CLIPS, WIDTH)
from mia_sprite import FRAME_MS
from tools.mia_walk_gait import walk_frames
from tools.mia_weight_grips import (PHASES, barbell_contacts, plate_centers, reconcile_grips,
                                   weight_pose, weight_tilt, wrist_and_grip)
from tools.reconcile_gym_art import FLOOR, MOUTH, exercise_scale, pose_arms, read_atlas

STANDING = ("idle", "talk0", "talk1", "talk2", "talk3")
BACKGROUND = "#263041"
# RGBA fingerprints of the approved and unchanged workout frames on e116ff6.
LOCKED_WORKOUTS = {
    'squats': '044279fd732f49503c6c868e762da7da077526505a601b33e27cb43a771965b6',
    'cycling': 'e0d158f89e1ffacb51e7e1de6a8d16eada7411e66e711f5911e476eff7c7225e',
    'stationary_cycling': '16b0f29032084416f6653d72adcd4bf94fa14775e66a4ede8aeedc121ebf3538',
}
WEIGHT_CROPS = {'curls': (3, 52, 109, 126), 'triceps': (3, 7, 109, 105),
                'lateral_raises': (3, 52, 110, 123), 'squats': (3, 37, 109, 135)}


def checked_frame(frame, label):
    alpha = frame.getchannel("A")
    left, top, right, bottom = alpha.getbbox()
    assert 2 <= left < right <= WIDTH - 2 and 2 <= top < bottom <= HEIGHT - 2, (label, alpha.getbbox())
    assert sum(alpha.histogram()[1:255]) == 0, (label, "Transparency fringe")
    pixels = {(i % WIDTH, i // WIDTH) for i, value in enumerate(alpha.tobytes()) if value}
    frontier = [pixels.pop()]
    for x, y in frontier:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                position = x + dx, y + dy
                if position in pixels:
                    pixels.remove(position)
                    frontier.append(position)
    assert not pixels, (label, "Detached pixels", len(pixels))


def validate(active, review):
    clips = (*STANDING, *DIRECTIONS, *ACTIVITIES)
    for clip in clips:
        frames = [(review if (clip, i) in review else active)[clip, i] for i in range(REGISTERED_CLIPS[clip])]
        for index, frame in enumerate(frames):
            checked_frame(frame, (clip, index))
        if clip in (*DIRECTIONS, *ACTIVITIES):
            assert len({frame.tobytes() for frame in frames}) == len(frames), (clip, "Repeated motion cell")
    for index in range(CLIPS["idle"]):
        standing = active["idle", index]
        assert standing.getbbox()[3] == FLOOR
        for clip in STANDING[1:]:
            speaking = active[clip, index].copy()
            speaking.paste(standing.crop(MOUTH), MOUTH[:2])
            assert speaking.tobytes() == standing.tobytes(), (clip, index, "Body shifted during speech")
    print("Checked 68 idle, voice and walk cells plus 56 workout cells for margins and clean alpha.")


def check_walk_contacts(source, active):
    for direction in DIRECTIONS:
        length = REGISTERED_CLIPS[direction]
        sole_centers = [[], []]
        for phase, (expected, legs) in enumerate(walk_frames(source, direction, pose_arms)):
            frame = active[direction, phase]
            assert frame.tobytes() == expected.tobytes(), (direction, phase, "Wrong gait pixels in atlas")
            for number, (leg, lift) in enumerate(legs):
                floor = FLOOR - lift
                assert leg.getbbox()[3] == floor
                supports = phase // (length // 2) == number
                assert supports == (lift == 0), (direction, phase, "Support leg did not alternate")
                box = (0, floor - 8, WIDTH, floor)
                shoe = leg.crop(box)
                painted, composed = shoe.tobytes(), frame.crop(box).tobytes()
                visible = sum(painted[i + 3] == 255 and painted[i:i + 4] == composed[i:i + 4]
                              for i in range(0, len(painted), 4))
                assert visible >= 45, (
                    direction, phase, "Shoe lost behind other leg")
                for divisor in (3, 4):
                    sampled = sum(leg.getpixel((x, y))[3] == 255 and leg.getpixel((x, y)) == frame.getpixel((x, y))
                                  for y in range(floor - 8, floor) if y % divisor == 0
                                  for x in range(0, WIDTH, divisor))
                    assert sampled >= 3, (direction, phase, divisor, "Shoe lost at status sprite size")
                left, _, right, _ = shoe.getbbox()
                if supports:
                    sole_centers[number].append((left + right) / 2)
        if direction in ("left", "right"):
            for centers in sole_centers:
                assert abs(centers[-1] - centers[0]) >= 25, (direction, "Support foot did not travel")
    print("Both shoes are visible through all 48 walking phases. Each leg supports and swings once per loop.")


def check_cycling_contacts(review):
    # The exercise source places the two grips at fixed points and puts the
    # near sole over the crank. The road atlas registers them one row lower.
    for clip in ("cycling", "stationary_cycling"):
        road = clip == "cycling"
        far_visible = 0
        for phase in range(CLIPS[clip]):
            frame = review[clip, phase]
            assert frame.getpixel((85, 71 + road)) == (200, 124, 85, 255), (clip, phase, "Near grip")
            assert frame.getpixel((98, 66 + road)) == (172, 103, 77, 255), (clip, phase, "Far grip")
            theta = (1 if road else -1) * tau * phase / CLIPS[clip]
            near = round(57 + 12 * cos(theta)), round(137 + 11 * sin(theta)) + road
            far = round(52 - 12 * cos(theta)), round(134 - 11 * sin(theta)) + road
            assert frame.getpixel(near) == (23, 12, 18, 255), (clip, phase, "Near shoe sole")
            pixel = frame.getpixel(far)
            assert pixel[3] == 255, (clip, phase, "Gap at the far pedal")
            far_visible += pixel == (16, 8, 12, 255)
        assert far_visible >= 3, (clip, "Far shoe never emerges from behind the chassis")
    print("Checked grip and pedal contact through all 16 bike frames, including the far pedal occlusion.")


def nearby_colors(frame, point):
    x, y = map(round, point)
    values = frame.crop((x - 2, y - 2, x + 3, y + 3)).tobytes()
    return [tuple(values[i:i + 3]) for i in range(0, len(values), 4) if values[i + 3] == 255]


def check_weight_grips(source, review):
    for clip, digest in LOCKED_WORKOUTS.items():
        assembled = b''.join(review[clip, i].tobytes() for i in range(CLIPS[clip]))
        assert sha256(assembled).hexdigest() == digest, (clip, "Reviewed artwork changed")
    proposal = reconcile_grips(source, read_atlas(EXERCISE_ASSET, EXERCISE_INDEX))
    for (clip, i), frame in proposal.items():
        assert review[clip, i].tobytes() == exercise_scale(frame, clip).tobytes(), (clip, i, "Grip pixels changed")
        phase = PHASES[i]
        if clip == 'triceps':
            hands, ends = barbell_contacts(phase)
        else:
            joints = weight_pose(phase, clip)
            hands = tuple(wrist_and_grip(*arm[1:], far=side == 1) for side, arm in enumerate(joints))
            ends = tuple(plate for side, grip in enumerate(hands)
                         for plate in plate_centers(grip, weight_tilt(clip, phase)[side], side == 1))
        for point in hands:
            warm = sum(r > g + 14 and r > b + 30 and g > b + 8 for r, g, b in nearby_colors(frame, point))
            assert warm >= 5, (clip, i, "Hand missed grip", point)
        for point in ends:
            purple = sum(b > g + 16 and r > g + 10 and b > .85 * r for r, g, b in nearby_colors(frame, point))
            assert purple >= 4, (clip, i, "Weight plate missing", point)
    print("Checked grip and plate placement in all 24 changed weight frames and exact pixels in the approved clips.")


def contact_sheet(rows, destination):
    cell_w = max(frame.width for row in rows for _, frame in row) + 10
    cell_h = max(frame.height for row in rows for _, frame in row) + 29
    width = max(len(row) for row in rows) * cell_w
    result = Image.new("RGB", (width, cell_h * len(rows)), "#161d29")
    draw = ImageDraw.Draw(result)
    for y, row in enumerate(rows):
        for x, (label, frame) in enumerate(row):
            px, py = x * cell_w, y * cell_h
            draw.rectangle((px + 2, py + 2, px + cell_w - 3, py + cell_h - 3), fill=BACKGROUND)
            result.paste(frame, (px + 5, py + 14), frame)
            draw.text((px + 6, py + cell_h - 16), label, fill="#e4e9f1")
    result.save(destination, optimize=True)


def gif(frames, path, duration):
    rendered = []
    for frame in frames:
        background = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        background.paste(frame, (0, 0), frame)
        rendered.append(background.resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.NEAREST))
    rendered[0].save(path, save_all=True, append_images=rendered[1:], duration=duration, loop=0, optimize=True)


def closeup(frame, box):
    crop = frame.crop(box)
    return crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.NEAREST)


def equipment_closeups(review, output):
    groups = (('bike', {'cycling': (22, 50, 105, 155), 'stationary_cycling': (22, 50, 105, 155)}),
              ('weights', WEIGHT_CROPS))
    for name, clips in groups:
        rows = []
        for clip, box in clips.items():
            closeups = []
            for phase in range(CLIPS[clip]):
                closeups.append((f"{clip} {phase + 1}", closeup(review[clip, phase], box)))
            rows.extend((closeups[:4], closeups[4:]))
        contact_sheet(rows, output / f"{name}-contacts.png")


def compare_grips(review, output):
    earlier = read_atlas(EXERCISE_ASSET, EXERCISE_INDEX)
    poses = (('curls', 3), ('curls', 4), ('triceps', 2), ('triceps', 4),
             ('lateral_raises', 4), ('lateral_raises', 5))
    before = [(f"Before {clip} {i + 1}", closeup(exercise_scale(earlier[clip, i], clip), WEIGHT_CROPS[clip]))
              for clip, i in poses]
    after = [(f"After {clip} {i + 1}", closeup(review[clip, i], WEIGHT_CROPS[clip])) for clip, i in poses]
    contact_sheet((before, after), output / "grip-comparison.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    output = parser.parse_args().directory
    output.mkdir(parents=True, exist_ok=True)
    source_before = read_atlas(GBA_RUNTIME_ASSET, GBA_INDEX)
    active = read_atlas(GBA_REGISTERED_ASSET, GBA_REGISTERED_INDEX, GBA_REGISTERED_SHA256)
    exercise = read_atlas(EXERCISE_REVIEW_ASSET, EXERCISE_INDEX, EXERCISE_REVIEW_SHA256)
    validate(active, exercise)
    # Historical gait algorithm checks apply to the archived registered atlas.
    check_walk_contacts(source_before, active)
    from mia_character import SIDE_ASSET, SIDE_INDEX, SIDE_COLUMNS, SIDE_SHA256
    assert sha256(SIDE_ASSET.read_bytes()).hexdigest() == SIDE_SHA256
    with Image.open(SIDE_ASSET) as sheet:
        assert sheet.size == (SIDE_COLUMNS * WIDTH, 2 * HEIGHT)
        for key, slot in SIDE_INDEX.items():
            x, y = slot % SIDE_COLUMNS * WIDTH, slot // SIDE_COLUMNS * HEIGHT
            frame = sheet.crop((x, y, x+WIDTH, y+HEIGHT)).convert("RGBA")
            checked_frame(frame, key)
            left, top, right, bottom = frame.getbbox()
            assert bottom == 170 and 137 <= bottom-top <= 141, (key, frame.getbbox())
            active[key] = frame
    for clip in ("left", "right"):
        assert len({active[clip,i].tobytes() for i in range(12)}) == 12
    print("Approved side walks: 24 distinct clean cells at approved scale. Visual sign-off by owner.")
    check_cycling_contacts(exercise)
    check_weight_grips(source_before, exercise)
    equipment_closeups(exercise, output)
    compare_grips(exercise, output)
    combined = active | exercise
    for name, clips in (("walking", DIRECTIONS), ("standing-and-speaking", STANDING), ("workout-review", ACTIVITIES)):
        rows = []
        for clip in clips:
            length = REGISTERED_CLIPS[clip]
            support = {"down": ("L foot", "R foot"), "up": ("R foot", "L foot"),
                       # New approved side frames are illustrated, not generated by historical gait model.
                       }.get(clip)
            rows.append([(f"{clip} {i + 1}" + (f"  {support[i // (length // 2)]}" if support else ""),
                          combined[clip, i]) for i in range(length)])
        sheet_rows = [half for row in rows for half in (row[:6], row[6:])] if name == "walking" else rows
        contact_sheet(sheet_rows, output / (name + ".png"))
        for clip, row in zip(clips, rows):
            if not clip.startswith("talk"):
                duration = FRAME_MS if clip in DIRECTIONS else 420 if clip == "idle" else 140
                gif([frame for _, frame in row], output / (clip + ".gif"), duration)
    gif([active[f"talk{i}", 0] for i in (0, 1, 2, 3, 2, 1)], output / "mouth-shapes.gif", 160)
    comparison = (("Idle", "idle", 0), ("Speaking", "talk2", 2), ("Forward", "down", 5), ("Rear", "up", 4), ("Right", "right", 5))
    contact_sheet([[(f"{version} {label}", frames[clip, index]) for label, clip, index in comparison]
                   for version, frames in (("0.8.1", source_before), ("0.8.2", active))], output / "before-after.png")


if __name__ == "__main__":
    main()
