"""Author corrections for the non-approved directions, keeping the rear exact.

NumPy, SciPy and Pillow are offline art tools. The application still consumes
only a checksum-verified PNG and a frame map.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mia_animation_084 as approved
from mia_character import DIRECTIONS, HEIGHT, WIDTH

PRIOR_INDEX_SHA256 = "39df16bffc207fd14934eaf61c2582d0f4d8c5cd9d22e23e64a724baeded4d0f"


def guide(frame, controls):
    """Translate an ankle with a restrained knee bend and a fixed pelvis."""
    grid=np.stack(np.meshgrid(np.arange(frame.width), np.arange(frame.height)), axis=-1).astype(float)
    fixed=[(x,y,0,0) for x in (29, 45, 56, 67, 83) for y in (112, 119)]
    for x,y,dx,dy,kx,ky in controls:
        fixed.extend(((x,y,dx,dy),(x,y+6,dx,dy),
                       (x-4,y,dx,dy),(x+4,y,dx,dy),
                       (kx,ky,dx*.48,dy*.46)))
    data=np.array(fixed)
    src=data[:,:2]; dst=src+data[:,2:]
    def basis(dist):
        u=np.minimum(dist/29,1)
        return (1-u)**4*(4*u+1)
    local=basis(np.linalg.norm(dst[:,None,:]-dst[None,:,:],axis=-1))
    offset=np.linalg.solve(local+np.eye(len(dst))*.02,src-dst)
    w=basis(np.linalg.norm(grid[:,:,None,:]-dst[None,None,:,:],axis=-1))
    p=grid+w@offset
    rgba=np.array(frame,dtype=float)
    rgba[:,:,:3]*=rgba[:,:,3:]/255
    coords=p.transpose(2,0,1)[::-1]
    result=np.stack([map_coordinates(rgba[:,:,i],coords,order=3,prefilter=True,mode="constant") for i in range(4)],axis=-1)
    result=result.clip(0,255)
    a=result[:,:,3:]
    result[:,:,:3]=np.divide(result[:,:,:3]*255,a,out=np.zeros_like(result[:,:,:3]),where=a>0)
    result=np.rint(result).clip(0,255).astype(np.uint8)
    result[:119]=np.asarray(frame)[:119]
    return Image.fromarray(result)

FRONT={
  0:[(47,155,0,1,49,138)],
  1:[(49,153,0,2,51,133)],
  2:[(50,151,0,3,51,133)],
  3:[(51,146,0,4,51,130)],
  4:[(51,146,0,5,51,130)],
  5:[(51,147,0,4,51,132)],
  6:[(51,149,0,3,51,133)],
  7:[(48,153,0,2,49,136)],
  8:[(48,154,0,2,49,136),(64,162,0,-1,63,137)],
  9:[(48,159,0,1,48,138),(64,158,0,-2,63,137)],
}

SIDE={
 "left":{
  0:[(30,159,3,0,43,134),(83,151,-4,1,73,139)],
  1:[(35,161,1,0,43,137),(79,148,-3,2,69,140)],
  2:[(39,163,0,0,43,137),(75,146,-3,1,66,139)],
  3:[(42,162,0,0,43,137),(69,145,-2,1,62,139)],
  4:[(44,162,0,0,44,137),(61,146,0,1,51,136)],
  5:[(43,160,2,1,44,138),(62,144,0,4,52,135)],
  6:[(36,160,6,1,45,136),(75,160,-6,-5,64,137)],
  7:[(38,161,3,0,46,137),(76,161,-4,-2,68,137)],
  8:[(36,160,2,0,44,137),(75,160,-1,-1,65,137)],
  9:[(30,158,3,0,41,136),(81,160,-3,0,71,139)],
  10:[(33,160,3,0,43,137),(79,160,-3,-1,69,140)],
  11:[(37,162,1,0,43,137),(77,155,-2,0,67,139)],
  12:[(40,163,0,0,43,137),(74,155,-1,-1,66,138)],
  13:[(43,162,0,0,45,137),(70,154,-2,-1,62,138)],
  14:[(45,163,0,0,45,137),(65,156,-1,-1,57,138)],
  15:[(45,163,0,0,45,138),(64,155,-2,-1,54,137)],
  16:[(45,163,1,0,44,138),(64,154,-1,0,53,137)],
  17:[(37,161,6,1,44,139),(78,157,-7,-2,65,138)],
  18:[(39,162,4,0,44,138),(79,159,-5,-3,65,138)],
  19:[(37,161,3,0,44,137),(78,157,-4,-1,67,137)],
 },
 "right":{
  0:[(33,161,4,0,49,134),(76,158,-3,0,69,135)],
  1:[(34,159,3,1,48,136),(75,161,-2,0,67,138)],
  2:[(35,156,3,1,48,137),(74,162,-2,0,66,138)],
  3:[(36,150,3,2,49,137),(72,163,-2,0,65,137)],
  4:[(34,150,4,0,49,135),(67,163,-1,0,64,139)],
  5:[(31,151,8,0,48,134),(63,163,0,0,62,140)],
  6:[(50,163,-4,-3,53,140),(56,157,1,-2,62,136)],
  7:[(49,160,1,1,55,140),(76,153,-8,1,67,137)],
  8:[(41,162,5,0,52,140),(72,154,-3,1,67,137)],
  9:[(34,161,6,0,49,137),(76,156,-3,0,68,137)],
  10:[(28,160,6,0,48,135),(80,158,-5,0,71,135)],
  11:[(31,159,5,0,49,134),(75,161,-3,0,66,136)],
  12:[(36,150,3,3,50,137),(71,163,-2,0,66,137)],
  13:[(34,150,5,2,48,135),(67,163,0,0,63,137)],
  14:[(33,150,6,2,49,134),(63,164,0,-1,62,139)],
  15:[],
  16:[],
  17:[(57,161,-3,0,57,142)],
  18:[(43,162,6,0,52,139),(70,153,-4,0,65,136)],
  19:[(35,161,5,0,51,139),(75,157,-4,0,67,137)],
 },
}
def registration(sequence):
    face=[]
    for frame in sequence:
        rgba=np.array(frame,dtype=np.int16)
        band=rgba[48:71]
        face_mask=((band[:,:,3]>120)&(band[:,:,0]>165)
                   &(band[:,:,1]>100)&(band[:,:,1]-band[:,:,2]>20))
        _,x=np.nonzero(face_mask)
        face.append(float(x.mean()))
    # Preserve a modest phase-locked counter-sway. Sudden pivot changes
    # from switching painted angles create the larger jumps.
    face=np.asarray(face)
    stable=(np.roll(face,2)+np.roll(face,1)+face+np.roll(face,-1)+np.roll(face,-2))/5
    target=np.median(face)+(stable-np.median(face))*.30
    offsets=np.rint(target-face).astype(int)
    return offsets

def join(pose, overlay, seam):
    """Join two separate body regions along a cut close to the authored line."""
    old=np.array(pose)
    shared=np.asarray(overlay)
    seam=seam.round().astype(int)
    # Choose the narrowest visible join near the authored cut. Each output
    # pixel belongs to one source region and overlapping limbs are discarded.
    rows=seam[None,:]+np.arange(-4,5)[:,None]
    columns=np.arange(pose.width)[None,:]
    a=old[rows,columns].astype(np.int16)
    b=shared[rows,columns].astype(np.int16)
    alpha_cost=np.abs(a[:,:,3]-b[:,:,3])*.55
    solid=(a[:,:,3]>0)&(b[:,:,3]>0)
    cost=(np.abs(a[:,:,:3]-b[:,:,:3]).mean(axis=-1)*solid
          + alpha_cost + np.abs(rows-seam[None,:])*3)
    seam_path=[]
    path_step=np.abs(np.arange(9)[:,None]-np.arange(9)[None,:])
    penalty=path_step**2*3+(path_step>2)*400
    last=cost[:,0]
    links=np.zeros_like(rows)
    for col in range(1,pose.width):
        move=last[:,None]+penalty
        links[:,col]=move.argmin(axis=0)
        last=move.min(axis=0)+cost[:,col]
    tail=int(last.argmin())
    for col in range(pose.width-1,-1,-1):
        seam_path.append(rows[tail,col])
        tail=links[tail,col]
    mask=np.arange(pose.height)[:,None]<np.asarray(seam_path[::-1])[None,:]
    old[mask]=shared[mask]
    return Image.fromarray(old)

def cap(direction, pose, head):
    # Keep the face registered across changes of walking contact.
    x=np.arange(pose.width)
    if direction=="down":
        seam=np.interp(x,(0,34,44,54,62,69,80,111),(94,92,76,75,75,76,93,94))
    elif direction=="left":
        seam=np.interp(x,(0,31,42,51,57,65,78,111),(78,78,74,72,73,86,96,96))
    else:
        seam=np.interp(x,(0,35,44,52,59,67,80,111),(96,96,87,76,72,75,79,79))
    return join(pose,head,seam)

def translate(frame, dx, dy=0):
    moved=Image.new('RGBA',frame.size)
    moved.paste(frame,(int(dx),int(dy)))
    return moved

def retarget(direction, source):
    """Keep the painted identities while matching the contacts at each phase."""
    seq=[]
    offsets=registration(source)
    head=translate(source[2],offsets[2])
    # Zero-based exposure indices. These left contacts use the exact
    # separated-shoe drawing instead of the prior deformed ankle silhouettes.
    clean_left_frames={6:8,17:19}
    # Use the torso and both original arms of the opposing right step.
    # The cut lies under the costume and leaves the contact pose below it.
    right_recovery={9:8,10:16,11:15}
    bob_lanes={"down":(1,1,0,0,-1,-1,0,1,1,1)*2,
               "left":(1,0,0,-1,-1,0,0,0,1,1,1,0,0,-1,-1,0,0,0,1,1),
               "right":(1,1,0,-1,-1,0,0,0,1,1,1,1,0,-1,-1,0,0,0,1,1)}
    for i,old in enumerate(source):
        donor=clean_left_frames.get(i,i) if direction=='left' else i
        old=source[donor]
        corr=FRONT[i%10] if direction=='down' else SIDE[direction][i]
        if direction=='down' and i>=10:
            corr=[(112-x,y,-dx,dy,112-kx,ky) for x,y,dx,dy,kx,ky in corr]
        frame=guide(old,corr) if corr else old
        frame=translate(frame,offsets[donor])
        if direction=='right' and i in right_recovery:
            upper_i=right_recovery[i]
            upper=translate(source[upper_i],offsets[upper_i])
            frame=join(frame,upper,np.full(frame.width,118))
        seq.append(cap(direction,frame,translate(head,0,bob_lanes[direction][i])))
    return seq


def digest(data):
    return sha256(data).hexdigest()


def tile_position(slot):
    return slot % 8 * WIDTH, slot // 8 * HEIGHT


def read_cell(sheet, slot):
    x, y = tile_position(slot)
    return sheet.crop((x, y, x + WIDTH, y + HEIGHT))


def build(output):
    prior_asset = approved.ASSET.with_name("gym-walk-continuous.png")
    prior_index = prior_asset.with_suffix(".json").read_bytes()
    assert digest(prior_index) == PRIOR_INDEX_SHA256
    prior = json.loads(prior_index)
    assert digest(prior_asset.read_bytes()) == prior["atlas_sha256"]
    assert digest(approved.ASSET.read_bytes()) == approved.ATLAS_SHA256
    with Image.open(prior_asset) as source, Image.open(approved.ASSET) as master:
        clips = prior["clips"]
        rear = clips["up"]
        # Retain both the rear's frame map and the indices of its added cells.
        atlas_cells = {slot: read_cell(source, slot) for kind, slot in rear["frames"]
                       if kind == "addition"}
        cursor = 0
        for direction in DIRECTIONS:
            if direction == "up":
                continue
            clip = clips[direction]
            poses = [read_cell(source, slot) if kind == "addition"
                     else read_cell(master, approved.SLOTS[direction][slot])
                     for kind, slot in clip["frames"]]
            corrected = []
            for frame in retarget(direction, poses):
                while cursor in atlas_cells:
                    cursor += 1
                atlas_cells[cursor] = frame
                corrected.append(["addition", cursor])
                cursor += 1
            clip["frames"] = corrected

    assert set(atlas_cells) == set(range(len(atlas_cells)))
    sheet = Image.new("RGBA", (8 * WIDTH, ((len(atlas_cells) + 7) // 8) * HEIGHT))
    hashes = []
    for slot in range(len(atlas_cells)):
        frame = atlas_cells[slot]
        sheet.paste(frame, tile_position(slot))
        hashes.append(digest(frame.tobytes()))
    assert len(hashes) == len(set(hashes))
    output.mkdir(parents=True, exist_ok=True)
    atlas = output / "gym-walk-targeted.png"
    sheet.save(atlas, optimize=True)
    atlas.with_suffix(".json").write_text(json.dumps({
        "source_sha256": approved.ATLAS_SHA256, "prior_index_sha256": PRIOR_INDEX_SHA256,
        "atlas_sha256": digest(atlas.read_bytes()), "cells": len(atlas_cells),
        "cell_dimensions": [WIDTH, HEIGHT], "clips": clips, "rgba_sha256": hashes,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
