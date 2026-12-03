"""Lay out the five registered figure views and the supplied expression studies."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

from build_master_reference import write_openraster
from build_mia_portrait_reference import font


ROOT = Path(__file__).resolve().parents[1] / "assets/reference/mia-baseline"
FIGURES = ROOT / "recovered/figure-study"
EXPRESSIONS = ROOT / "source/mia-baseline-age35.png"
OUTPUT = ROOT / "anatomy-boards/character"
VIEWS = (
    ("front", "Front"), ("three-quarter-front", "Three-quarter front"),
    ("side", "Side"), ("three-quarter-rear", "Three-quarter rear"), ("rear", "Rear"),
)
FACE_COLUMNS = ((1180, 1292), (1297, 1414), (1419, 1532))
FACE_ROWS = ((49, 174), (180, 302), (308, 433))
SIZE = (1840, 857)
FLOOR = 719


def read_figures(path):
    views = []
    for name, label in VIEWS:
        with Image.open(path / f"{name}.png") as image:
            figure = image.convert("RGBA")
        alpha = figure.getchannel("A")
        bounds = alpha.point(lambda value: 255 if value >= 96 else 0).getbbox()
        if bounds is None or alpha.getextrema()[0] != 0:
            raise ValueError(f"Expected a transparent full-body figure for {name}")
        views.append((label, figure.crop(bounds)))
    return views


def build(figure_directory, expression_path, destination):
    figures = read_figures(figure_directory)
    with Image.open(expression_path) as source:
        if source.size != (1536, 1024):
            raise ValueError("Expression locations use the original 1536 × 1024 MIA sheet")
        expressions = source.convert("RGBA")
    paper = Image.new("RGBA", SIZE, "#22212b")
    line = "#585266"
    ink = "#f2ece6"
    subdued = "#bbb0c2"
    accent = "#d5acd8"
    guides = ImageDraw.Draw(paper)
    guides.text((42, 21), "MIA", fill=ink, font=font("Serif", 70))
    guides.text((220, 31), "Character anatomy", fill=ink, font=font("Sans", 30))
    guides.text((222, 76), "Age 35  /  Standing turnaround", fill=accent, font=font("Sans", 18))
    guides.line((42, 124, 1798, 124), fill=line)
    guides.rounded_rectangle((41, 149, 1371, 774), radius=12, fill="#2b2835")
    guides.line((57, FLOOR, 1356, FLOOR), fill="#5d4d62")
    guides.rounded_rectangle((1394, 149, 1798, 774), radius=12, fill="#2b2835")
    guides.text((1420, 172), "Expressions", fill=ink, font=font("Sans", 24))
    guides.text((1420, 669), "Fictional character reference", fill=subdued, font=font("Sans", 17))
    guides.text((1420, 701), "Warm key light · Soft reflected fill", fill=subdued, font=font("Sans", 15))
    guides.line((42, 804, 1798, 804), fill=line)
    guides.text((42, 821), "Registered figure and illustrated portrait", fill=subdued, font=font("Sans", 16))

    layers = []
    scale = min(529 / max(frame.height for _, frame in figures),
                226 / max(frame.width for _, frame in figures))
    for col, (label, figure) in enumerate(figures):
        width, height = round(figure.width * scale), round(figure.height * scale)
        center = 174 + 265 * col
        scaled = figure.resize((width, height), Image.Resampling.LANCZOS)
        layers.append((label, scaled, center - width // 2, FLOOR - height, True))
        guides.text((center, 741), label, fill=ink, font=font("Sans", 17), anchor="mt")
    for row, (top, bottom) in enumerate(FACE_ROWS):
        for col, (left, right) in enumerate(FACE_COLUMNS):
            face = expressions.crop((left, top, right, bottom))
            face.thumbnail((117, 127), Image.Resampling.LANCZOS)
            layers.append((f"Expression {row * 3 + col + 1}", face, 1417 + 122 * col, 220 + 137 * row, True))

    merged = paper.copy()
    for _, layer, x, y, _ in layers:
        merged.alpha_composite(layer, (x, y))
    destination.mkdir(parents=True, exist_ok=True)
    merged.convert("RGB").save(destination / "character-anatomy-board.png")
    write_openraster(destination / "character-anatomy-board.ora", SIZE,
                     [*reversed(layers), ("Board and labels", paper, 0, 0, True)], merged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", type=Path, default=FIGURES)
    parser.add_argument("--expressions", type=Path, default=EXPRESSIONS)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(args.figures, args.expressions, args.output)


if __name__ == "__main__":
    main()
