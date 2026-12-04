"""Optional native art and approved paired pixel-art and detail strips."""
import hashlib
import json
from pathlib import Path
from struct import unpack
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from mia_character import ART, CLIPS, HEIGHT, OUTFITS, WIDTH

DETAIL_SCALE = 4
PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
DETAIL_ROOT = ART.parent / "detail"
PACK_ROOT = ART.parent / "replacements"
PACK_SCALES = (1, DETAIL_SCALE)
PACK_CLIPS = tuple(clip for clip in CLIPS if clip != "private")


def strip_member(clip, scale):
    return f"{clip}/{scale}x.png"


def hex_digest(value, length):
    return isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value)


def approved_clips(root):
    """Read the reviewed registry once and retain hashes for complete pairs."""
    try:
        with (root / "approved.json").open("rb") as source:
            registry = json.loads(source.read(256 * 1024))
    except (OSError, ValueError):
        return {}
    if (not isinstance(registry, dict) or registry.get("schema") != 1
            or not hex_digest(registry.get("source_revision"), 40)
            or not isinstance(registry.get("outfits"), dict)):
        return {}
    result = {}
    for outfit in OUTFITS:
        entries = registry["outfits"].get(outfit)
        if not isinstance(entries, dict):
            continue
        for clip in PACK_CLIPS:
            hashes = entries.get(clip)
            if isinstance(hashes, list) and len(hashes) == 2 and all(hex_digest(h, 64) for h in hashes):
                result[outfit, clip] = tuple(hashes)
    return result


def approved_strips(root, outfit, clip, hashes):
    """Verify both strips before either desktop view starts using the clip."""
    strips = []
    try:
        with ZipFile(root / f"{outfit}.zip") as pack:
            for scale, expected in zip(PACK_SCALES, hashes, strict=True):
                width, height = WIDTH * scale, HEIGHT * scale * CLIPS[clip]
                member = pack.getinfo(strip_member(clip, scale))
                if member.file_size > width * height * 4 + 64 * 1024:
                    return ()
                data = pack.read(member)
                if (data[:16] != PNG_HEADER or len(data) < 29
                        or unpack(">II", data[16:24]) != (width, height)
                        or data[24:29] != b"\x08\x06\x00\x00\x00"
                        or hashlib.sha256(data).hexdigest() != expected):
                    return ()
                strips.append(data)
    except (OSError, BadZipFile, KeyError, ValueError, RuntimeError, ZlibError):
        return ()
    return tuple(strips)

def png_size(path):
    try:
        with Path(path).open("rb") as source:
            header = source.read(24)
        if len(header) == 24 and header[:16] == PNG_HEADER:
            return unpack(">II", header[16:])
    except OSError:
        pass
    return None

def detail_clip(root, outfit, clip, count, width, height):
    """Return a complete candidate clip or no candidate; never mix frames."""
    if any(not name or Path(name).name != name or name in (".", "..")
           for name in (outfit, clip)):
        return ()
    paths = tuple(Path(root) / outfit / clip / f"{i:02d}.png"
                  for i in range(count))
    size = width * DETAIL_SCALE, height * DETAIL_SCALE
    return paths if paths and all(png_size(path) == size for path in paths) else ()

def portrait_divisor(height, width, cell_height=176, cell_width=112):
    """Fit a full character while reserving at least 70% of width for chat."""
    for factor, reduction in ((2, 1), (3, 2), (1, 1), (3, 4), (1, 2), (1, 3), (1, 4)):
        w, h = cell_width * factor // reduction, cell_height * factor // reduction
        if h + 12 <= height and w + 12 <= width * 0.30:
            return (factor, reduction)
    return (1, 4)

def scaling(divisor, native_scale=1):
    """Translate legacy divisors or fractional display sizes for Tk copy."""
    if isinstance(divisor, tuple):
        factor, reduction = divisor
    else:
        factor, reduction = max(1, -divisor), max(1, divisor)
    # Reduce fractions where possible; detail images use their native resolution.
    from math import gcd
    reduction *= native_scale
    common = gcd(factor, reduction)
    return factor // common, reduction // common
