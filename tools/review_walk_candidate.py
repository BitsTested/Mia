"""Review-only walking candidate QA. Does not write production assets."""
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "docs/visual-evidence/spritework-0.8.2"
ART = ROOT / "assets/sprites/character"
W, H = 112, 176
DIRECTIONS = ("down", "up", "left", "right")

def frame(sheet, slot, columns):
    x, y = (slot % columns) * W, (slot // columns) * H
    return sheet.crop((x, y, x + W, y + H))

def inspect(cell):
    alpha = cell.getchannel("A")
    bounds = alpha.getbbox()
    assert bounds is not None, "Empty frame"
    pixels = alpha.tobytes()
    pending = {i for i, v in enumerate(pixels) if v}
    sizes = []
    while pending:
        first = pending.pop()
        queue = deque([first])
        count = 1
        while queue:
            n = queue.popleft()
            x, y = n % W, n // W
            for yy in range(max(0, y-1), min(H, y+2)):
                for xx in range(max(0, x-1), min(W, x+2)):
                    p = yy*W+xx
                    if p in pending:
                        pending.remove(p)
                        queue.append(p)
                        count += 1
        sizes.append(count)
    return {
        "bounds": bounds, "height": bounds[3]-bounds[1],
        "components": sorted(sizes, reverse=True),
        "binary_alpha": set(pixels) <= {0, 255},
        "two_pixel_margin": bounds[0]>=2 and bounds[1]>=2 and bounds[2]<=W-2 and bounds[3]<=H-2,
        "rgba_sha256": sha256(cell.tobytes()).hexdigest(),
    }

def main():
    candidate = Image.open(REVIEW / "walk-art-candidate.png").convert("RGBA")
    prior = Image.open(ART / "gym-registered.png").convert("RGBA")
    exercise = Image.open(ART / "gym-registered-exercises.png").convert("RGBA")
    assert candidate.size == (12*W, 4*H)
    report = {"status": "structural only; visual approval pending", "directions": {}}
    for row, direction in enumerate(DIRECTIONS):
        frames = [frame(candidate, row*12+i, 12) for i in range(12)]
        details = [inspect(cell) for cell in frames]
        assert len({d["rgba_sha256"] for d in details}) == 12, direction
        assert all(d["binary_alpha"] and d["two_pixel_margin"] and len(d["components"]) == 1 and d["bounds"][3] == 171 for d in details), direction
        changed = sum(cell.tobytes() != frame(prior, 20+row*12+i, 8).tobytes() for i,cell in enumerate(frames))
        assert changed == (0 if row < 2 else 12), direction
        with Image.open(REVIEW / f"walk-candidate-{direction}.gif") as preview:
            assert preview.n_frames == 12 and preview.size == (W*2,H*2), direction
            for phase in range(12):
                preview.seek(phase)
                preview.load()
        report["directions"][direction] = {"frames": details, "changed": changed, "gif_frames": 12}
    draft = Image.open(REVIEW / "idle-exercise-body-draft.png").convert("RGBA")
    assert draft.size == (W,H)
    report["model_comparison"] = {name: inspect(cell) for name,cell in (
        ("existing_idle", frame(prior,0,8)),
        ("neutral_curl_reference", frame(exercise,8,8)),
        ("approved_squat_standing_reference", frame(exercise,24,8)),
        ("exercise_idle_draft", draft),
    )}
    report["idle_draft_note"] = "Review only: hand/wrist seams, standing scale, idle cycle and visemes not approved."
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
