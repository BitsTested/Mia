"""Author a complementary front stride and selected single-source transition poses."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"qa"/"1ef7"))
import mia_animation_084 as source
from mia_character import DIRECTIONS, HEIGHT, WIDTH
from build_walk import POSES, pose

# The rear view already has alternating contact. The new poses bridge the
# standing exposure and the return to it. Each row names the single source,
# then the two ankle correspondences through contact and recovery.
BRIDGES = {
    "up": {0: (0, ((44,156,46,152),(65,157,64,157))),
           9: (9, ((47,151,45,154),(59,157,62,157)))},
    "left": {0: (1, ((65,148,59,151),(45,157,47,157))),
             9: (9, ((71,148,64,151),(43,157,47,157)))},
    "right": {0: (1, ((53,150,55,153),(62,155,62,157))),
              9: (9, ((49,151,52,154),(65,156,64,157)))},
}
# The front source has a single unilateral step. Centers are paired through
# the front waist/neck so the new limb pose shares the approved torso scale.
FRONT_AXES = (56,56,56,56,56,57,57,56,56,56)


def opposite_front(frame, axis):
    """Reconstruct the complementary limb pose from the same costume pixels.

    The head, face and upper hair rows come directly from the source. Across
    the two shoulder rows the symmetry axis eases into the body so the
    repaired arm pose joins the preserved upper silhouette.
    """
    rgba = np.array(frame)
    opposed = rgba.copy()
    pivot = WIDTH - 1 - 2 * axis
    reversed_body = np.roll(rgba[:, ::-1], -pivot, axis=1)
    opposed[82:] = reversed_body[82:]
    # Front hair tips sit outside this narrow neckline. Retain the source
    # upper silhouette and transition only through the enclosed upper chest.
    for y in range(78,82):
        alpha = (y-77)/5
        span = slice(axis-13,axis+13)
        opposed[y,span] = np.rint(rgba[y,span]*(1-alpha)+reversed_body[y,span]*alpha).astype(np.uint8)
    return Image.fromarray(opposed)


def build(output):
    output.mkdir(parents=True,exist_ok=True)
    assert hashlib.sha256(source.ASSET.read_bytes()).hexdigest()==source.ATLAS_SHA256
    master=Image.open(source.ASSET).convert("RGBA")
    clips={}
    additions=[]

    def original(direction, phase):
        cell=source.SLOTS[direction][phase]
        x,y=cell%8*WIDTH,cell//8*HEIGHT
        return master.crop((x,y,x+WIDTH,y+HEIGHT))

    def add(image):
        index=len(additions)
        additions.append(image)
        return ["addition",index]

    for direction in DIRECTIONS:
        frames=[]
        if direction=="down":
            frames.extend(["original",phase] for phase in range(10))
            trailing=original(direction,9)
            recovery=pose(trailing,((49,145,48,151),(64,156,65,156)))
            frames.append(add(recovery))
            for phase,axis in enumerate(FRONT_AXES):
                approved=original(direction,phase)
                opposite=opposite_front(approved,axis)
                assert approved.crop((0,0,WIDTH,78)).tobytes()==opposite.crop((0,0,WIDTH,78)).tobytes()
                frames.append(add(opposite))
            frames.append(add(opposite_front(recovery,FRONT_AXES[-1])))
            timings=[50,50,50,60,60,60,60,60,50,50,50]*2
        else:
            for phase in range(10):
                frames.append(["original",phase])
                if phase in BRIDGES[direction]:
                    reference,points=BRIDGES[direction][phase]
                elif phase in POSES[direction]:
                    reference,points=phase,POSES[direction][phase]
                else:
                    continue
                frames.append(add(pose(original(direction,reference),points)))
            timings=[80,70]*(len(frames)//2)
        assert len(frames)==len(timings) and sum(timings)==1200
        clips[direction]={"frames":frames,"ms":timings}

    hashes=[hashlib.sha256(frame.tobytes()).hexdigest() for frame in additions]
    assert len(set(hashes))==len(additions)
    atlas=Image.new("RGBA",(8*WIDTH,((len(additions)+7)//8)*HEIGHT))
    for index, frame in enumerate(additions):
        atlas.paste(frame,(index%8*WIDTH,index//8*HEIGHT))
    path=output/"gym-walk-refined.png"
    atlas.save(path,optimize=True)
    path.with_suffix(".json").write_text(json.dumps({
        "source_sha256":source.ATLAS_SHA256,"atlas_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "cells":len(additions),"cell_dimensions":[WIDTH,HEIGHT],"clips":clips,"rgba_sha256":hashes,
    },indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    build(Path(sys.argv[1]))
