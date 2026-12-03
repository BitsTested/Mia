"""Assemble the standing MIA portraits and the earlier grooming study."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from build_master_reference import ROOT

VIEWS = {
    "front": 0,
    "three-quarter-front": 0,
    "side": 16,
    "three-quarter-rear": 14,
    "rear": 14,
}
POSES = (*VIEWS, *(f"reach_{n}" for n in range(4)), *(f"wash_{n}" for n in range(8)))
# Portrait and neckline contours in the earlier 224 x 288 portrait coordinates.
MASKS = (
    ((54,17),(145,17),(146,74),(137,74),(129,68),(117,72),(108,69),(99,69),(91,83),(82,94),(68,114),(57,106)),
    ((54,17),(150,17),(154,74),(149,80),(139,75),(132,71),(125,70),(112,72),(102,72),(94,78),(85,80),(78,94),(58,95)),
    ((63,17),(143,17),(153,65),(135,72),(126,69),(112,72),(108,86),(103,96),(91,107),(80,117),(68,98)),
    ((62,17),(152,17),(149,69),(137,82),(134,103),(124,119),(112,123),(92,118),(86,109),(83,89),(73,81),(60,77)),
    ((63,17),(123,17),(121,76),(112,79),(105,74),(96,71),(84,73),(75,76),(69,77),(67,68)),
)
ANCHOR = (115, 111, 114, 112, 90)
WIDTH, HEIGHT = 448, 576
Y, X = np.mgrid[:HEIGHT, :WIDTH]

# Measured on the 990 x 660 preview of the source head sheet. The first
# placement anchor follows the skull. The vertical span ends at the chin.
# Destination anchors align each cutout with its posed Blender neck.
STANDING_HEADS = {
    "front": ((184, 10, 225), (223, 33, 97), 98),
    "three-quarter-front": ((498, 11, 224), (226, 33, 98), 98),
    "side": ((840, 11, 225), (234, 33, 98), 101),
    "three-quarter-rear": ((171, 333, 540), (226, 33, 98), 99),
    "rear": ((494, 336, 542), (224, 33, 98), 98),
}
# Exposed skin on the registered 448 x 576 cutouts. The rear view is hair.
STANDING_SKIN = {
    "front": ((213,53),(220,47),(229,47),(234,54),(239,65),(242,73),(241,81),
              (237,89),(231,95),(233,103),(236,109),(242,112),(243,124),
              (205,124),(207,112),(212,106),(214,95),(209,89),(205,80),
              (206,71),(209,62)),
    "three-quarter-front": ((227,53),(234,47),(241,49),(246,57),(249,65),
                            (251,73),(250,83),(246,90),(240,96),(239,102),
                            (242,109),(247,116),(247,124),(206,124),(209,114),
                            (215,106),(216,94),(211,89),(216,81),(213,77),
                            (216,73),(222,68),(224,62)),
    "side": ((251,50),(255,51),(257,60),(256,66),(259,72),(263,76),(262,80),
             (258,81),(260,84),(258,88),(258,94),(254,97),(241,99),(240,106),
             (242,116),(243,124),(222,124),(223,110),(225,102),(225,94),
             (222,87),(223,82),(228,81),(231,76),(240,70),(247,65),(250,58)),
    "three-quarter-rear": ((256,68),(259,71),(259,80),(258,87),(256,94),
                           (252,101),(250,99),(249,94),(246,86),(247,81),
                           (250,76),(254,74)),
}

# Oklab conversion keeps the exposure correction independent of complexion.
LINEAR_TO_LMS = np.array(((.4122214708, .5363325363, .0514459929),
                         (.2119034982, .6806995451, .1073969566),
                         (.0883024619, .2817188376, .6299787005)))
LMS_TO_LAB = np.array(((.2104542553, .7936177850, -.0040720468),
                       (1.9779984951, -2.4285922050, .4505937099),
                       (.0259040371, .7827717662, -.8086757660)))
LAB_TO_LMS = np.linalg.inv(LMS_TO_LAB)
LMS_TO_LINEAR = np.linalg.inv(LINEAR_TO_LMS)


def standing_portraits():
    source = Image.open(ROOT / "source/mia-head-turnaround.png").convert("RGBA")
    if source.size != (1536, 1024):
        raise ValueError("Expected the 1536 x 1024 MIA head sheet")
    ratio = source.width / 990
    portraits = {}
    for index, view in enumerate(VIEWS):
        (sx, top, chin), (dx, crown, jaw), _ = STANDING_HEADS[view]
        row, col = divmod(index, 3)
        left, upper = 512 * col, 512 * row
        tile = source.crop((left, upper, left + 512, upper + 512))
        tile.putalpha(tile.getchannel("A").point(lambda a: min(255, max(0, (a - 9) * 255 // 233))))
        scale = (jaw - crown) / ((chin - top) * ratio)
        extent = round(512 * scale)
        layer = Image.new("RGBA", (WIDTH, HEIGHT))
        layer.alpha_composite(
            tile.resize((extent, extent), Image.Resampling.LANCZOS),
            (round(dx - (sx * ratio - left) * scale), round(crown - (top * ratio - upper) * scale)),
        )
        portraits[view] = layer
    return portraits


def portrait_layers():
    source = Image.open(ROOT / "recovered/illustrated-model-and-grooming.png").convert("RGBA")
    split = round(source.height * .47)
    portraits = []
    for index in range(5):
        row, col = divmod(index, 3)
        top, bottom = (0, split) if row == 0 else (split, source.height)
        crop = source.crop((col * source.width // 3, top, (col + 1) * source.width // 3, bottom))
        alpha = crop.getchannel("A")
        bounds = alpha.point(lambda a: 255 if a >= 110 else 0).getbbox()
        if not bounds:
            raise ValueError("Recover the original illustrated reference first")
        crop.putalpha(alpha.point(lambda a: 0 if a < 82 else min(255, round((a - 82) * 255 / 160))))
        crop = crop.crop(bounds)
        target = (round(crop.width * 502 / crop.height), 502)
        actor = Image.new("RGBA", (WIDTH, HEIGHT))
        actor.alpha_composite(crop.resize(target, Image.Resampling.LANCZOS),
                              ((WIDTH-target[0])//2, 42))
        mask = Image.new("L", actor.size)
        ImageDraw.Draw(mask).polygon([(2*x,2*y) for x,y in MASKS[index]],fill=255)
        data = np.array(actor)
        red, green, blue, alpha = data.astype(int).transpose((2,0,1))
        allow = np.array(mask) > 0
        allow[(Y>120) & (blue>red+1) & (blue>green+2)] = False
        if index == 3:
            allow[(Y>165) & (red>137) & (red-blue>37)] = False
        if index == 4:
            allow[(Y<98) & (abs(X-184)>20) & (red>119) & (red-blue>44)] = False
        data[:, :, 3] = alpha * allow
        portraits.append(Image.fromarray(data))
    return portraits


def body_pixels(render, bounce):
    frame = Image.open(render).convert("RGBA")
    if frame.size != (WIDTH,HEIGHT):
        raise ValueError(f"Incorrect source render size for {render}")
    data = np.array(frame)
    colors = data[:, :, :3].astype(float)
    colors = colors * np.array((.98,.96,.92)) + np.array((4,3,1))
    luma = colors @ np.array((.2126,.7152,.0722))
    colors += (bounce * np.clip((180-luma)/85,0,1))[:, :, None] * np.array((1.2,1,.78))
    data[:, :, :3] = np.clip(np.rint(colors/4)*4,0,255).astype(np.uint8)
    return data


def srgb_to_oklab(rgb):
    srgb = rgb.astype(float) / 255
    linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055)**2.4)
    return np.cbrt(linear @ LINEAR_TO_LMS.T) @ LMS_TO_LAB.T


def oklab_to_srgb(lab):
    linear = np.clip((lab @ LAB_TO_LMS.T)**3 @ LMS_TO_LINEAR.T, 0, 1)
    srgb = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear**(1 / 2.4) - .055)
    return np.rint(255 * srgb).astype(np.uint8)


def match_standing_skin(head, body, view, cut):
    if view not in STANDING_SKIN:
        return head
    shape = Image.new("L", (WIDTH, HEIGHT))
    ImageDraw.Draw(shape).polygon(STANDING_SKIN[view], fill=255)
    band = np.asarray(shape.filter(ImageFilter.GaussianBlur(.85))) / 255
    rgb = head[:, :, :3]
    red, green, blue = rgb.astype(float).transpose(2, 0, 1)
    skin = (band * (np.asarray(shape) != 0) * np.clip((red - 78) / 25, 0, 1)
            * np.clip((red - blue - 26) / 22, 0, 1) * np.clip((green - blue - 4) / 10, 0, 1))
    ink = skin > 0
    head_lab = srgb_to_oklab(rgb[ink])
    body_lab = srgb_to_oklab(body[ink, :3])

    # Each camera gets a complexion grade from corresponding lit face pixels.
    face = ((Y[ink] >= 51) & (Y[ink] <= 92) & (skin[ink] > .7)
            & (head[ink, 3] > 220) & (body[ink, 3] > 240)
            & (head_lab[:, 0] > .40) & (body_lab[:, 0] > .40))
    tone = head_lab.copy()
    if face.any():
        limit = np.array((.095, .022, .028))
        delta = np.median(body_lab[face], axis=0) - np.median(head_lab[face], axis=0)
        tone += np.clip(delta, -limit, limit)

    # The neck needs its own lighting transition. Fade into the actual
    # rendered skin wherever both layers cover the shoulder and neckline.
    seam = np.clip((Y[ink] - (cut - 3)) / 20, 0, 1)
    seam = seam**2 * (3 - 2 * seam) * np.clip((body[ink, 3].astype(float) - 128) / 110, 0, 1)
    tone += (body_lab - tone) * seam[:, None]
    rgb[ink] = oklab_to_srgb(head_lab + (tone - head_lab) * skin[ink, None])
    return head


def combine_standing(render, portrait, view, bounce):
    data = body_pixels(render, bounce)
    _, _, cut = STANDING_HEADS[view]
    head = match_standing_skin(np.array(portrait), data, view, cut)
    data[:, :, 3] = (data[:, :, 3] * np.clip((Y - cut) / 8, 0, 1)).astype(np.uint8)
    result = Image.fromarray(data)
    result.alpha_composite(Image.fromarray(head))
    return result


def combine_grooming(render, portrait, index, bounce):
    data = body_pixels(render, bounce)
    alpha = data[:, :, 3]
    skull = (abs(X-224)<38) & (Y>44) & (Y<84) & (alpha>128)
    center = round(X[skull].mean()) if skull.any() else 224
    alpha[(abs(X-center)<=32) & (Y<106)] = 0
    result = Image.fromarray(data)
    result.alpha_composite(portrait, (center-2*ANCHOR[index], -6))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("standing", type=Path, help="The five fixed-camera renders from the recovered Blender scene")
    p.add_argument("gestures", type=Path, help="Original reach and wash render directory")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    standing = Image.new("RGB", (5 * 315, HEIGHT + 60), "#2b2536")
    grooming = Image.new("RGB", (4 * 224, 3 * 312), "#2b2536")
    guide = ImageDraw.Draw(standing)
    guide.text((18,16),"MIA   /   UNCLOTHED FIGURE STUDY   /   REVIEW", fill="white")
    standing_heads = standing_portraits()
    grooming_heads = portrait_layers()
    for n, name in enumerate(POSES):
        if name in VIEWS:
            frame = combine_standing(args.standing/(name+".png"), standing_heads[name], name, VIEWS[name])
            piece = frame.crop((67,0,382,HEIGHT))
            standing.paste(piece,(n*315,35),piece)
            guide.text((n*315+20,HEIGHT+38),name.replace("-"," "),fill="white")
        else:
            index = 0 if name.startswith("reach") else 4
            frame = combine_grooming(args.gestures/(name+".png"), grooming_heads[index],
                                     index, 14 if index == 4 else 0)
            tile = frame.resize((224,288),Image.Resampling.LANCZOS)
            row,col = divmod(n-len(VIEWS),4)
            grooming.paste(tile,(224*col,312*row),tile)
            ImageDraw.Draw(grooming).text((224*col+14,312*row+290),name,fill="white")
        frame.save(args.output/(name+".png"))
    standing.save(args.output/"unclothed-turnaround.png")
    grooming.save(args.output/"recovered-grooming-contact-sheet.png")


if __name__ == "__main__":
    main()
