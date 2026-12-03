"""Bake review-only pose crops and an editable OpenRaster turnaround with Pillow."""
from collections import deque
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile
import json

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "assets/reference/mia-baseline"
SOURCE = ROOT / "source/refined-turnaround-rgba.png"
VIEWS = (
    ("front", 0, 416),
    ("three-quarter-front", 416, 764),
    ("side", 764, 1001),
    ("three-quarter-rear", 1001, 1338),
    ("rear", 1338, 1774),
)
CELL = (360, 895)
FLOOR = 873
TITLE = 66
JOINTS = (
    "crown", "chin", "cervical", "shoulder_left", "shoulder_right",
    "elbow_left", "elbow_right", "wrist_left", "wrist_right", "hip_left",
    "hip_right", "knee_left", "knee_right", "ankle_left", "ankle_right",
)
# Read from the candidate art at a proportional 1050-pixel width.
# Left and right describe MIA's body. Profile landmarks behind the body are omitted.
LANDMARKS = (
    ((139,12),(139,81),(139,98),(188,119),(91,119),(202,192),(76,191),(212,254),(64,255),
     (162,244),(113,244),(176,358),(102,358),(189,481),(90,481)),
    ((345,13),(327,87),(349,101),(386,120),(305,116),(402,192),(294,191),(400,254),(276,253),
     (357,248),(317,244),(367,360),(318,356),(371,482),(299,482)),
    ((523,13),(506,83),(529,100),(536,120),None,(529,192),None,(508,256),None,
     (533,248),None,(529,353),None,(535,480),None),
    ((701,13),(681,84),(705,104),(677,119),(750,119),(652,192),(761,190),(631,256),(766,254),
     (681,250),(735,245),(678,357),(743,352),(678,479),(741,471)),
    ((904,13),None,(902,102),(852,122),(954,121),(836,191),(971,192),(827,253),(979,253),
     (873,246),(932,247),(869,357),(943,356),(864,479),(950,479)),
)
LIMBS = (
    (0,1),(1,2),(2,3),(2,4),(3,5),(4,6),(5,7),(6,8),
    (2,9),(2,10),(9,10),(9,11),(10,12),(11,13),(12,14),
)


def connected_silhouette(image):
    alpha = image.getchannel("A")
    width, height = image.size
    solid = bytearray(value >= 100 for value in alpha.tobytes())
    largest = []
    for start in range(len(solid)):
        if not solid[start]:
            continue
        group = []
        queue = deque([start])
        solid[start] = 0
        while queue:
            index = queue.popleft()
            group.append(index)
            y, x = divmod(index, width)
            for xx, yy in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if 0 <= xx < width and 0 <= yy < height and solid[yy * width + xx]:
                    nearby = yy * width + xx
                    solid[nearby] = 0
                    queue.append(nearby)
        if len(group) > len(largest):
            largest = group
    if not largest:
        raise ValueError("The selected figure has no opaque silhouette")
    mask = bytearray(width * height)
    for index in largest:
        mask[index] = 255
    edge = Image.frombytes("L", image.size, bytes(mask)).filter(ImageFilter.MaxFilter(5))
    cleaned = image.copy()
    cleaned.putalpha(Image.composite(alpha.point(lambda a: a if a >= 16 else 0),
                                     Image.new("L", image.size), edge))
    return cleaned


def png(image):
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def write_openraster(path, size, layers, merged):
    document = ElementTree.Element("image", w=str(size[0]), h=str(size[1]), name="MIA age-35 turnaround", version="0.0.3")
    stack = ElementTree.SubElement(document, "stack")
    with ZipFile(path, "w", ZIP_DEFLATED) as writer:
        writer.writestr("mimetype", "image/openraster", ZIP_STORED)
        for index, (name, image, x, y, visible) in enumerate(layers):
            layer_path = f"data/layer-{index}.png"
            ElementTree.SubElement(stack, "layer", name=name, src=layer_path, x=str(x), y=str(y),
                                   opacity="1.0", visibility="visible" if visible else "hidden",
                                   attrib={"composite-op": "svg:src-over"})
            writer.writestr(layer_path, png(image))
        writer.writestr("stack.xml", ElementTree.tostring(document, encoding="utf-8"))
        writer.writestr("mergedimage.png", png(merged))
        thumbnail = merged.copy()
        thumbnail.thumbnail((256, 256), Image.Resampling.LANCZOS)
        writer.writestr("Thumbnails/thumbnail.png", png(thumbnail))


def main():
    source = Image.open(SOURCE)
    if source.mode != "RGBA" or source.size != (1774, 887):
        raise ValueError("Use the full-resolution RGBA master source")
    bg = Image.new("RGBA", (CELL[0] * len(VIEWS), CELL[1] + TITLE + 62), "#272433")
    guides = Image.new("RGBA", bg.size)
    guide = ImageDraw.Draw(guides)
    guide.line((0,TITLE + FLOOR,bg.width,TITLE + FLOOR), fill="#d2acfc", width=1)
    draw = ImageDraw.Draw(bg)
    draw.text((22, 16), "MIA   /   AGE 35   /   MASTER TURNAROUND FOR REVIEW",
              fill="#f6eafa", font=ImageFont.load_default(size=22))
    layers = []
    measurements = {}
    factor = source.width / 1050
    for index, (name, left, right) in enumerate(VIEWS):
        figure = connected_silhouette(source.crop((left,0,right,source.height)))
        x0,y0,x1,y1 = figure.getbbox()
        tile = figure.crop((x0,y0,x1,y1))
        offset_x = (CELL[0] - tile.width) // 2
        offset_y = FLOOR - tile.height
        if offset_x < 5 or offset_y < 5:
            raise ValueError(f"{name} has inadequate clearance")
        cell = Image.new("RGBA", CELL)
        cell.alpha_composite(tile, (offset_x,offset_y))
        cell.save(ROOT / "poses" / (name + ".png"))
        pos_x = CELL[0] * index
        layers.append((name, cell, pos_x, TITLE, True))
        draw.text((pos_x + 25, TITLE + CELL[1] + 12), name.replace("-", " ").title(),
                  fill="#f6eafa", font=ImageFont.load_default(size=18))
        joints = {
            joint: [round(point[0] * factor) - left - x0 + offset_x,
                    round(point[1] * factor) - y0 + offset_y]
            for joint, point in zip(JOINTS, LANDMARKS[index]) if point is not None
        }
        for a,b in LIMBS:
            if JOINTS[a] in joints and JOINTS[b] in joints:
                x,y = joints[JOINTS[a]]
                xx,yy = joints[JOINTS[b]]
                guide.line((pos_x+x,TITLE+y,pos_x+xx,TITLE+yy),fill="#c8f7fb",width=2)
        for x,y in joints.values():
            gx,gy = pos_x+x,TITLE+y
            guide.ellipse((gx-4,gy-4,gx+4,gy+4),fill="#ce9bff",outline="#272433")
        measurements[name] = {"crop_xyxy_in_source": [left+x0,y0,left+x1,y1],
                              "bounds_xyxy_in_pose": cell.getbbox(), "landmarks_xy": joints}

    merged = bg.copy()
    for _, cell, x, y, _ in layers:
        merged.alpha_composite(cell,(x,y))
    merged.save(ROOT / "master-turnaround.png")
    guided = merged.copy()
    guided.alpha_composite(guides)
    guided.save(ROOT / "joint-landmarks.png")
    write_openraster(ROOT / "master-turnaround.ora", merged.size,
                     [("Skeletal landmarks (study)", guides, 0, 0, False), *layers,
                      ("Review background and labels", bg, 0, 0, True)], merged)
    (ROOT / "landmarks.json").write_text(json.dumps({
        "state": "owner visual approval pending",
        "coordinates": "origin top-left of each native pose PNG",
        "source_sha256": sha256(SOURCE.read_bytes()).hexdigest(),
        "canvas_size": CELL,
        "ground_line_y": FLOOR,
        "landmark_method": "manual 2D estimates, omit occluded joints",
        "views": measurements,
    }, indent=2) + "\n", encoding="utf-8")
    heights = [v["bounds_xyxy_in_pose"][3] - v["bounds_xyxy_in_pose"][1] for v in measurements.values()]
    print(f"{len(measurements)} native RGBA poses on baseline y={FLOOR}, height range {min(heights)}–{max(heights)} pixels.")


if __name__ == "__main__":
    main()
