"""Lay out the registered three-quarter MIA reference as a portrait plate."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "assets/reference/mia-baseline"
FIGURE = REFERENCE / "recovered/figure-study/three-quarter-front.png"
OUTPUT = REFERENCE / "anatomy-boards/portrait/mia-three-quarter-portrait.png"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
PAPER = "#222329"
INK = "#f4e9dc"
SECONDARY = "#cec1b2"
ACCENT = "#e0af87"


def font(name, size):
    path = FONT_DIR / f"DejaVu{name}.ttf"
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size)


def backdrop(size, center):
    width, height = size
    y, x = np.ogrid[0:height, 0:width]
    glow = np.exp(-(((x / width - center[0]) / .48) ** 2 + ((y / height - center[1]) / .53) ** 2))
    rim = np.clip((.74 - x / width - .4 * y / height) * 2, 0, 1) * glow
    rgb = np.array([40, 39, 47]) + glow[..., None] * [49, 39, 29] + rim[..., None] * [14, 12, 8]
    return Image.fromarray(np.rint(rgb).astype(np.uint8)).convert("RGBA")


def place(panel, figure, height, bottom, center):
    width = round(figure.width * height / figure.height)
    resized = figure.resize((width, height), Image.Resampling.LANCZOS)
    panel.alpha_composite(resized, (round(center - width / 2), bottom - height))


def figure_inputs(path):
    with Image.open(path) as image:
        figure = image.convert("RGBA")
    bbox = figure.getchannel("A").point(lambda a: 255 if a >= 96 else 0).getbbox()
    if not bbox:
        raise ValueError(f"Missing figure silhouette in {path}")

    figure = figure.crop(bbox)
    alpha = figure.getchannel("A")
    if alpha.getextrema()[0] != 0 or alpha.getextrema()[1] < 240:
        raise ValueError(f"Expected an isolated opaque figure in {path}")
    upper_height = round(figure.height * .42)
    upper = figure.crop((0, 0, figure.width, upper_height))
    return figure, upper


def build(figure, upper):
    plate = Image.new("RGBA", (1160, 900), PAPER)
    draw = ImageDraw.Draw(plate)
    small = font("Sans", 15)
    draw.text((46, 31), "CHARACTER REFERENCE", font=small, fill=ACCENT)
    draw.text((42, 49), "MIA", font=font("Serif", 69), fill=INK)
    draw.text((366, 86), "Three-quarter figure study", font=font("Sans", 25), fill=INK)
    draw.line((46, 136, 1114, 136), fill="#625951")

    full = backdrop((463, 648), (.36, .36))
    shadow = ImageDraw.Draw(full)
    shadow.ellipse((145, 626, 321, 636), fill="#45404a")
    place(full, figure, 620, 632, 234)
    plate.alpha_composite(full, (46, 156))

    detail = backdrop((585, 648), (.33, .22))
    place(detail, upper, 536, 549, 302)
    detail_draw = ImageDraw.Draw(detail)
    detail_draw.line((26, 568, 559, 568), fill="#81706a")
    detail_draw.text((26, 594), "WARM SKIN LIGHT", font=small, fill=SECONDARY)
    # Sample the source torso by luminance rank, leaving its color untouched.
    torso = np.asarray(upper)[round(upper.height * .51):, upper.width // 3:upper.width * 2 // 3]
    visible = torso[:, :, :3][torso[:, :, 3] >= 245]
    if not len(visible):
        raise ValueError("Expected visible torso pixels in the neutral three-quarter source")
    luminance = visible @ [.2126, .7152, .0722]
    ranked = visible[np.argsort(luminance)]
    for index, percentile in enumerate((.13, .36, .61, .87)):
        color = tuple(int(channel) for channel in ranked[round((len(ranked) - 1) * percentile)])
        x = 238 + index * 76
        detail_draw.rectangle((x, 588, x + 69, 620), fill=color)
    plate.alpha_composite(detail, (529, 156))

    draw.text((46, 820), "Full figure", font=font("Sans", 19), fill=INK)
    draw.text((529, 820), "Face and upper torso", font=font("Sans", 19), fill=INK)
    draw.line((46, 855, 1114, 855), fill="#625951")
    draw.text((46, 867), "Fictional character  /  Registered illustrated portrait and figure", font=small, fill=SECONDARY)
    draw.text((1114, 867), "Neutral stance", font=small, fill=SECONDARY, anchor="ra")
    return plate.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path, default=FIGURE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    figure, upper = figure_inputs(args.figure)
    plate = build(figure, upper)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Source", args.figure.name + " / existing MIA three-quarter figure composite")
    metadata.add_text("Source silhouettes", f"{figure.width}×{figure.height} full; {upper.width}×{upper.height} detail")
    plate.save(args.output, pnginfo=metadata, optimize=True)
    print(f"{args.output}: {plate.width}×{plate.height} plate from {figure.width}×{figure.height} figure")


if __name__ == "__main__":
    main()
