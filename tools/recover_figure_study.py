"""Assemble the earlier MIA rig renders using the recovered illustrated portrait crops."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from build_master_reference import ROOT

VIEWS = {
    "front": 1,
    "three-quarter-front": 0,
    "side": 2,
    "three-quarter-rear": 3,
    "rear": 3,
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


def combine(render, portrait, index, bounce):
    frame = Image.open(render).convert("RGBA")
    if frame.size != (WIDTH,HEIGHT):
        raise ValueError(f"Incorrect source render size for {render}")
    data = np.array(frame)
    alpha = data[:, :, 3]
    skull = (abs(X-224)<38) & (Y>44) & (Y<84) & (alpha>128)
    center = round(X[skull].mean()) if skull.any() else 224
    alpha[(abs(X-center)<=32) & (Y<106)] = 0
    colors = data[:, :, :3].astype(float)
    colors = colors * np.array((.98,.96,.92)) + np.array((4,3,1))
    luma = colors @ np.array((.2126,.7152,.0722))
    colors += (bounce * np.clip((180-luma)/85,0,1))[:, :, None] * np.array((1.2,1,.78))
    data[:, :, :3] = np.clip(np.rint(colors/4)*4,0,255).astype(np.uint8)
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
    portraits = portrait_layers()
    for n, name in enumerate(POSES):
        if name in VIEWS:
            index = VIEWS[name]
            frame = combine(args.standing/(name+".png"), portraits[index], index, (0,0,16,14)[index])
            piece = frame.crop((67,0,382,HEIGHT))
            standing.paste(piece,(n*315,35),piece)
            guide.text((n*315+20,HEIGHT+38),name.replace("-"," "),fill="white")
        else:
            index = 0 if name.startswith("reach") else 4
            frame = combine(args.gestures/(name+".png"), portraits[index],index,14 if index==4 else 0)
            tile = frame.resize((224,288),Image.Resampling.LANCZOS)
            row,col = divmod(n-len(VIEWS),4)
            grooming.paste(tile,(224*col,312*row),tile)
            ImageDraw.Draw(grooming).text((224*col+14,312*row+290),name,fill="white")
        frame.save(args.output/(name+".png"))
    standing.save(args.output/"unclothed-turnaround.png")
    grooming.save(args.output/"recovered-grooming-contact-sheet.png")


if __name__ == "__main__":
    main()
