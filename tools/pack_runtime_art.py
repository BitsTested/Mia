"""Stage paired logical and detail art from an immutable master source."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import CLIPS, HEIGHT, OUTFITS, WIDTH
from mia_detail_art import PACK_CLIPS, PACK_SCALES, hex_digest, strip_member


def read_strip(directory, clip, scale):
    width, height = WIDTH * scale, HEIGHT * scale
    count = CLIPS[clip]
    names = {f"{n:02d}.png" for n in range(count)}
    if {path.name for path in directory.iterdir()} != names:
        raise ValueError(f"{directory} needs exactly {count} numbered PNGs")
    strip = Image.new("RGBA", (width, height * count))
    for n in range(count):
        path = directory / f"{n:02d}.png"
        with Image.open(path) as frame:
            if (frame.format != "PNG" or frame.mode != "RGBA" or frame.size != (width, height)
                    or getattr(frame, "n_frames", 1) != 1):
                raise ValueError(f"{path} must be a static {width} × {height} RGBA PNG")
            bounds = frame.getchannel("A").getbbox()
            if bounds is None or not (scale <= bounds[0] and scale <= bounds[1]
                                      and bounds[2] <= width - scale and bounds[3] <= height - scale):
                raise ValueError(f"{path} needs visible art and a transparent border at least {scale}px wide")
            strip.paste(frame, (0, n * height))
    return strip


def write_pack(outfit_dir, path):
    clips = {}
    with ZipFile(path, "w") as pack:
        for folder in sorted(outfit_dir.iterdir()):
            clip = folder.name
            if not folder.is_dir() or clip not in PACK_CLIPS:
                raise ValueError(f"Unsupported replacement clip {folder}")
            if {item.name for item in folder.iterdir()} != {f"{scale}x" for scale in PACK_SCALES}:
                raise ValueError(f"{folder} needs paired 1x and 4x directories")
            strips = [read_strip(folder / f"{scale}x", clip, scale) for scale in PACK_SCALES]
            logical, detailed = strips
            if logical.resize(detailed.size, Image.Resampling.NEAREST).tobytes() == detailed.tobytes():
                raise ValueError(f"{folder} needs independently authored detail pixels")
            hashes = []
            for scale, strip in zip(PACK_SCALES, strips, strict=True):
                with BytesIO() as png:
                    strip.save(png, format="PNG")
                    data = png.getvalue()
                pack.writestr(ZipInfo(strip_member(clip, scale)), data)
                hashes.append(hashlib.sha256(data).hexdigest())
            clips[clip] = hashes
    if not clips:
        raise ValueError(f"No complete clips in {outfit_dir}")
    return clips


def stage(source, output, revision):
    if not hex_digest(revision, 40):
        raise ValueError("Use the full lowercase Git commit SHA for the master source")
    if output.exists():
        raise FileExistsError(f"Choose a new staging directory: {output}")
    outfits = {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".mia-art-", dir=output.parent) as temp:
        staging = Path(temp) / "candidate"
        staging.mkdir()
        for folder in sorted(source.iterdir()):
            if not folder.is_dir() or folder.name not in OUTFITS:
                raise ValueError(f"Unsupported outfit {folder}")
            outfits[folder.name] = write_pack(folder, staging / f"{folder.name}.zip")
        if not outfits:
            raise ValueError(f"No outfit exports in {source}")
        manifest = {"schema": 1, "source_revision": revision, "outfits": outfits}
        (staging / "candidate.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        staging.rename(output)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args()
    try:
        manifest = stage(args.source, args.output, args.source_revision)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Staged {sum(map(len, manifest['outfits'].values()))} paired clips in {args.output}")


if __name__ == "__main__":
    main()
