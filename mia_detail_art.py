"""Optional native-detail artwork for the full-body renderer.
The small pixel-art avatar is deliberately independent. A clip is eligible only
when all its frames exist with the same native dimensions and valid PNG headers.
No asset is synthesized or enlarged here, and no runtime dependencies are added.
"""
from pathlib import Path
from struct import unpack

DETAIL_SCALE = 4
PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"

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
