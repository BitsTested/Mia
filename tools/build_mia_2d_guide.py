"""Build the lossless MIA 2D master review PDF with Pillow and ReportLab."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

BASELINE = (
    Path(__file__).resolve().parents[1]
    / "assets/reference/mia-baseline"
)
ART = BASELINE / "anatomy-boards/drawn-2d"
OUTPUT = ART / "MIA-2D-master-guide.pdf"
WIDTH = 612
MARGIN = 28
CONTENT = WIDTH - MARGIN * 2
PAPER = "#231f2b"
PANEL = "#332b3f"
FOREGROUND = "#f8eef7"
SECONDARY = "#d4c1da"
ACCENT = "#dab6ed"

CLIP_NAMES = {
    "idle": "Idle",
    "talk0": "Speech 0",
    "talk1": "Speech 1",
    "talk2": "Speech 2",
    "talk3": "Speech 3",
    "down": "Walk down",
    "up": "Walk up",
    "left": "Walk left",
    "right": "Walk right",
    "curls": "Curls",
    "squats": "Squats",
    "stationary_cycling": "Stationary cycling",
    "jogging": "Jogging",
    "lateral_raises": "Lateral raises",
}


def read_rgb(relative, root=ART):
    with Image.open(root / relative) as image:
        return image.convert("RGBA")


def read_manifest(relative):
    return json.loads((ART / relative).read_text(encoding="utf-8"))


def cell(sheet, rect):
    x, y, w, h = rect
    return sheet.crop((x, y, x + w, y + h))


def color(pdf, fill):
    pdf.setFillColor(HexColor(fill))


def picture(pdf, image, x, y, width, height, pixel_scale=1):
    if pixel_scale > 1:
        image = image.resize(
            (image.width * pixel_scale, image.height * pixel_scale),
            Image.Resampling.NEAREST,
        )
    scale = min(width / image.width, height / image.height)
    w, h = image.width * scale, image.height * scale
    pdf.drawImage(ImageReader(image), x + (width - w) / 2, y + (height - h) / 2,
                  width=w, height=h, mask="auto")


class Guide:
    def __init__(self, output, atlas_hash):
        self.pdf = canvas.Canvas(str(output), pageCompression=1, invariant=1)
        self.pdf.setTitle("MIA | 2D master reference guide")
        self.pdf.setAuthor("Project MIA")
        self.pdf.setSubject("Native-pixel anatomy, motion, and wardrobe review")
        self.atlas_hash = atlas_hash
        self.number = 0

    def page(self, title, description, height):
        self.number += 1
        pdf = self.pdf
        pdf.setPageSize((WIDTH, height))
        color(pdf, PAPER)
        pdf.rect(0, 0, WIDTH, height, fill=1, stroke=0)
        page_key = f"page-{self.number}"
        pdf.bookmarkPage(page_key)
        pdf.addOutlineEntry(title, page_key)

        color(pdf, ACCENT)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(MARGIN, height - 32, "PROJECT MIA  /  2D MASTER REFERENCE")
        color(pdf, FOREGROUND)
        pdf.setFont("Helvetica-Bold", 28)
        pdf.drawString(MARGIN, height - 68, title)
        color(pdf, SECONDARY)
        pdf.setFont("Helvetica", 13)
        pdf.drawString(MARGIN, height - 92, description)
        pdf.setStrokeColor(HexColor("#554660"))
        pdf.line(MARGIN, height - 106, WIDTH - MARGIN, height - 106)
        pdf.line(MARGIN, 44, WIDTH - MARGIN, 44)
        pdf.setFont("Helvetica", 10)
        pdf.drawString(MARGIN, 26, f"Visual review  /  Atlas {self.atlas_hash[:12]}")
        pdf.drawRightString(WIDTH - MARGIN, 26, f"{self.number:02d}")
        return pdf

    def board(self, title, description, image, pixel_scale=1):
        board_height = min(CONTENT * image.height / image.width, 620)
        pdf = self.page(title, description, board_height + 172)
        picture(pdf, image, MARGIN, 56, CONTENT, board_height, pixel_scale)
        pdf.showPage()

    def cards(self, title, description, cards, columns, rows, cell_height):
        gap = 10
        height = 176 + rows * cell_height + (rows - 1) * gap
        pdf = self.page(title, description, height)
        card_width = (CONTENT - (columns - 1) * gap) / columns
        for index, (image, label) in enumerate(cards):
            row, column = divmod(index, columns)
            x = MARGIN + column * (card_width + gap)
            y = height - 119 - (row + 1) * cell_height - row * gap
            color(pdf, PANEL)
            pdf.roundRect(x, y, card_width, cell_height, 7, fill=1, stroke=0)
            picture(pdf, image, x + 6, y + 26, card_width - 12, cell_height - 32, 2)
            color(pdf, FOREGROUND)
            pdf.setFont("Helvetica-Bold", 12)
            pdf.drawString(x + 10, y + 10, label)
        pdf.showPage()

    def save(self):
        self.pdf.save()


def comparison_page(guide, atlas, records, title, views):
    page_height = 875
    pdf = guide.page(title, "Equal display height and a common foot line within each view.", page_height)
    columns = (
        ("Native pixel art", "Original 112 × 176 sprite"),
        ("Detailed figure study", "Illustrated head + rendered body"),
        ("Polygonal model", "Mesh render with provisional head"),
    )
    card_width = CONTENT / len(columns)
    for col, (label, source) in enumerate(columns):
        center = MARGIN + (col + .5) * card_width
        color(pdf, FOREGROUND)
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawCentredString(center, 748, label)
        color(pdf, SECONDARY)
        pdf.setFont("Helvetica", 10.5)
        pdf.drawCentredString(center, 732, source)

    figure_height = 257
    for row, (view, index, cue) in enumerate(views):
        native = cell(atlas, records[index]["cell_xywh"])
        illustrated = read_rgb(f"recovered/figure-study/{view}.png", BASELINE)
        polygonal = read_rgb(f"anatomy-boards/technical/{view}.png", BASELINE)
        floor = 434 - row * 328
        color(pdf, ACCENT)
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(MARGIN, floor + figure_height + 18, view.replace("-", " ").title())
        pdf.setStrokeColor(HexColor("#554660"))
        pdf.line(MARGIN, floor, WIDTH - MARGIN, floor)
        for col, image in enumerate((native, illustrated, polygonal)):
            art = image.crop(image.getchannel("A").getbbox())
            picture(pdf, art, MARGIN + col * card_width + 3, floor,
                    card_width - 6, figure_height, pixel_scale=2 if col == 0 else 1)
        color(pdf, SECONDARY)
        pdf.setFont("Helvetica", 11.5)
        pdf.drawString(MARGIN, floor - 19, cue)

    color(pdf, SECONDARY)
    pdf.setFont("Helvetica", 10.5)
    pdf.drawString(MARGIN, 63, "The sprite gait and neutral standing references keep their original poses.")
    pdf.showPage()


def atlas_pages(guide, atlas, records):
    for start in range(0, 84, 12):
        cards = []
        for record in records[start:start + 12]:
            art = cell(atlas, record["cell_xywh"])
            if sha256(art.tobytes()).hexdigest() != record["rgba_sha256"]:
                raise ValueError(f"Atlas cell {record['index']} differs from the manifest")
            clip = CLIP_NAMES[record["clip"]]
            label = f"{record['index'] + 1:02d}  {clip} / {record['step'] + 1}"
            cards.append((art, label))
        guide.cards(f"Motion atlas {start + 1:02d}–{start + 12:02d}",
                    "Ordered native 112 × 176 cells, enlarged for review.",
                    cards, columns=3, rows=4, cell_height=175)


def shower_pages(guide):
    meta = read_manifest("shower/manifest.json")
    actors = read_rgb("shower/actor-atlas.png")
    water = read_rgb("shower/water-atlas.png")
    room = read_rgb("shower/room.png")
    frames = meta["frames"]
    duration = meta["duration_ms"]
    if [frame["index"] for frame in frames] != list(range(20)):
        raise ValueError("Expected all 20 shower cells in sequence")
    for start in range(0, 20, 4):
        cards = []
        for frame in frames[start:start + 4]:
            index = frame["index"]
            rect = frame["rect_xywh"]
            scene = Image.alpha_composite(
                Image.alpha_composite(room, cell(actors, rect)), cell(water, rect)
            )
            stage = "Water running" if frame["water_on"] else "Dry"
            if frame["valve_contact"]:
                stage = "Valve on" if frame["water_on"] else "Valve off"
            label = f"{index + 1:02d}  /  {index * duration / 1000:.2f} s  /  {stage}"
            cards.append((scene, label))
        guide.cards(f"Shower {start + 1:02d}–{start + 4:02d}",
                    f"Native room, character and water layers. {duration} ms per frame.",
                    cards, columns=2, rows=2, cell_height=290)


def build(output):
    rl_config.useA85 = False
    atlas_path = ART / "atlas/mia-native-84.png"
    with Image.open(atlas_path) as source:
        atlas = source.convert("RGBA")
    meta = read_manifest("atlas/atlas-manifest.json")
    records = meta["frames"]
    if [record["index"] for record in records] != list(range(84)):
        raise ValueError("Expected all 84 atlas cells in sequence")

    # Load each named plate before opening the PDF output.
    profiles = read_rgb("atlas/mia-native-profiles.png")
    form = read_rgb("atlas/mia-form-study.png")
    wardrobe = read_rgb("atlas/mia-wardrobe-proof.png")
    raised = read_rgb("raised/raised-native.png")
    guide = Guide(output, sha256(atlas_path.read_bytes()).hexdigest())
    guide.board("Character profiles", "Front, three-quarter, left, right and rear views.", profiles)
    guide.board("Anatomical form and values", "Contour and color studies from the native 2D artwork.", form)
    comparison_page(guide, atlas, records, "Cross-style study | Front and side", (
        ("front", 20, "Compare shoulder width, pelvis width and knee height."),
        ("side", 38, "Follow the ribcage, pelvis and ankle through the side silhouette."),
    ))
    comparison_page(guide, atlas, records, "Cross-style study | Rear and oblique", (
        ("rear", 26, "Track the back and hip contours into the thighs and calves."),
        ("three-quarter-front", 0, "Follow the same landmarks as the torso turns toward the viewer."),
    ))
    guide.board("Wardrobe layers", "Body base, independent gym outfit and composited sprite.", wardrobe)
    atlas_pages(guide, atlas, records)
    shower_pages(guide)
    guide.board("Raised-leg study", "Full native frame with the support mat and both feet visible.", raised, 4)
    guide.save()
    return guide.number


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    count = build(args.output)
    print(f"Saved {count} pages to {args.output}")
