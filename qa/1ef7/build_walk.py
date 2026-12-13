"""Build additive, single-source gait poses from reviewed joint positions.

Each entry reconstructs the mid-pose below the torso from one opaque limb
silhouette. The existing head and clothing pixels are retained above y=103.
Never crossfade two foot silhouettes or mirror a direction.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import mia_animation_084 as source
from mia_character import DIRECTIONS, HEIGHT, WIDTH

# Independent native-cell ankle anchors selected for transitions where both
# feet are visible. Negative Z is represented by an upward screen movement.
# Each tuple gives (x, y) at the source and the artist-adjusted midpoint.
POSES = {
    "left": {
        2: ((40, 154, 37, 154), (77, 151, 80, 147)),
        3: ((31, 155, 31, 156), (80, 145, 78, 142)),
        6: ((40, 154, 37, 153), (78, 153, 81, 153)),
        8: ((39, 157, 42, 157), (77, 146, 75, 147)),
    },
    "right": {
        1: ((48, 155, 46, 155), (62, 145, 66, 146)),
        2: ((43, 157, 40, 156), (72, 148, 77, 150)),
        5: ((35, 144, 37, 143), (62, 155, 67, 155)),
        6: ((34, 144, 32, 148), (79, 153, 82, 153)),
    },
    "down": {
        1: ((49, 151, 49, 148), (68, 156, 68, 156)),
        3: ((49, 148, 50, 145), (62, 157, 62, 157)),
        6: ((53, 145, 53, 148), (66, 157, 66, 157)),
        8: ((44, 146, 46, 147), (51, 156, 51, 156)),
    },
    "up": {
        1: ((50, 147, 50, 149), (65, 156, 65, 156)),
        2: ((45, 149, 45, 150), (57, 156, 57, 156)),
        6: ((56, 156, 55, 156), (72, 148, 72, 151)),
        7: ((49, 156, 49, 156), (65, 149, 65, 151)),
    },
}


def pose(frame, anchors):
    # Map the two articulated leg regions independently. A stable pelvis and
    # a fixed ankle get zero displacement. Interpolate just spatial sampling
    # of the one source; alpha stays premultiplied around its existing edges.
    points = [(x,y,x,y) for x in (25,49,64,86) for y in (103,119)]
    for x,y,tx,ty in anchors:
        points.extend(((x,y,tx,ty),(x,y+7,tx,ty+7),
                       (x,y-19,x+(tx-x)*.45,y-19+(ty-y)*.4)))
    original = np.array([(x,y) for x,y,_,_ in points],dtype=float)
    moved = np.array([(x,y) for _,_,x,y in points],dtype=float)

    def basis(distance):
        unit = np.minimum(distance/40,1)
        return (1-unit)**4*(4*unit+1)

    distances = np.linalg.norm(moved[:,None,:]-moved[None,:,:],axis=2)
    offsets = np.linalg.solve(basis(distances)+np.eye(len(points))*.015,original-moved)
    grid = np.stack(np.meshgrid(np.arange(WIDTH),np.arange(HEIGHT)),axis=-1).astype(float)
    distance = np.linalg.norm(grid[:,:,None,:]-moved[None,None,:,:],axis=-1)
    shift = basis(distance)@offsets
    shift *= np.clip((grid[:,:,1:2]-103)/14,0,1)
    sample = grid+shift
    low = np.floor(sample).astype(int)
    fraction = sample-low
    rgba = np.asarray(frame,dtype=float)/255
    rgba[:,:,:3] *= rgba[:,:,3:4]
    rendered = np.zeros_like(rgba)
    xx, yy = low[:,:,0],low[:,:,1]
    for dx,dy in ((0,0),(0,1),(1,0),(1,1)):
        sx,sy=xx+dx,yy+dy
        valid = (sx>=0)&(sx<WIDTH)&(sy>=0)&(sy<HEIGHT)
        weight=(fraction[:,:,0] if dx else 1-fraction[:,:,0])*(fraction[:,:,1] if dy else 1-fraction[:,:,1])
        rendered[valid]+=rgba[sy[valid],sx[valid]]*weight[valid,None]
    alpha=rendered[:,:,3:4]
    rendered[:,:,:3]=np.divide(rendered[:,:,:3],alpha,out=np.zeros_like(rendered[:,:,:3]),where=alpha>0)
    data=np.rint(rendered*255).clip(0,255).astype(np.uint8)
    data[:104]=np.asarray(frame)[:104]
    return Image.fromarray(data)


def main(path):
    path.mkdir(parents=True,exist_ok=True)
    assert hashlib.sha256(source.ASSET.read_bytes()).hexdigest()==source.ATLAS_SHA256
    sheet=Image.open(source.ASSET).convert("RGBA")
    additions=Image.new("RGBA",(8*WIDTH,2*HEIGHT))
    clips={}
    hashes=[]
    for direction in DIRECTIONS:
        slots=[]
        timings=[]
        for phase,cell in enumerate(source.SLOTS[direction]):
            slots.append(["original",phase])
            if phase not in POSES[direction]:
                timings.append(120)
                continue
            left,top=cell%8*WIDTH,cell//8*HEIGHT
            frame=sheet.crop((left,top,left+WIDTH,top+HEIGHT))
            intermediate=pose(frame,POSES[direction][phase])
            assert frame.tobytes()!=intermediate.tobytes()
            assert frame.crop((0,0,WIDTH,104)).tobytes()==intermediate.crop((0,0,WIDTH,104)).tobytes()
            index=len(hashes)
            hashes.append(hashlib.sha256(intermediate.tobytes()).hexdigest())
            additions.paste(intermediate,(index%8*WIDTH,index//8*HEIGHT))
            slots.append(["addition",index])
            timings.extend((60,60))
        clips[direction]={"frames":slots,"ms":timings}
    assert len(set(hashes))==16
    atlas=path/"gym-walk-1ef7.png"
    additions.save(atlas,optimize=True)
    (path/"gym-walk-1ef7.json").write_text(json.dumps({
        "source_sha256":source.ATLAS_SHA256,"atlas_sha256":hashlib.sha256(atlas.read_bytes()).hexdigest(),
        "cells":16,"cell_dimensions":[WIDTH,HEIGHT],"clips":clips,"rgba_sha256":hashes,
    },indent=2)+"\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
