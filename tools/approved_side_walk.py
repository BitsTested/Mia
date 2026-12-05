"""Exact owner-approved side-walk artwork and non-side preservation checks."""
from pathlib import Path
from hashlib import sha256
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
W,H=112,176
SOURCE=ROOT/"tools/art/side-walk-owner-approved.png"
SOURCE_SHA="2c5c8965270f5f1920b2a90d4e91fc0667e4e2c07baff2b8d8fef30c2fab422a"
UNCHANGED_RGBA_SHA="e6d903f8c841c6a05f6843ba470f2a270fe3cfc678e1bcabd361f8adf6a742b1"

def load_approved():
    assert sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA
    with Image.open(SOURCE) as png:
        assert png.mode=="RGBA" and png.size==(12*W,2*H)
        sheet=png.copy()
    frames={}
    for row,direction in enumerate(("left","right")):
        for i in range(12):
            cell=sheet.crop((i*W,row*H,(i+1)*W,(row+1)*H))
            a=cell.getchannel("A")
            l,t,r,b=a.getbbox()
            assert l>=2 and r<=W-2 and b==170 and 137<=b-t<=141
            assert not sum(a.histogram()[1:255])
            pending={j for j,v in enumerate(a.tobytes()) if v}
            queue=[pending.pop()]
            for j in queue:
                x,y=j%W,j//W
                for yy in range(max(0,y-1),min(H,y+2)):
                    for xx in range(max(0,x-1),min(W,x+2)):
                        k=yy*W+xx
                        if k in pending:
                            pending.remove(k)
                            queue.append(k)
            assert not pending,(direction,i,"detached pixels")
            frames[direction,i]=cell
        assert len({frames[direction,i].tobytes() for i in range(12)})==12
    return frames

def verify_registered_side_walk(active):
    approved=load_approved()
    for key,frame in approved.items():
        assert active[key].tobytes()==frame.tobytes(),(key,"approved pixels changed")
    with Image.open(ROOT/"assets/sprites/character/gym-registered.png") as image:
        atlas=image.convert("RGBA")
    assert atlas.size==(896,2464)
    digest=sha256()
    for i in range(112):
        if 44<=i<68: continue
        x,y=i%8*W,i//8*H
        digest.update(atlas.crop((x,y,x+W,y+H)).tobytes())
    assert digest.hexdigest()==UNCHANGED_RGBA_SHA,"Non-side atlas pixels changed"
    print("All 24 approved walking cells match; 88 other atlas cells preserved exactly.")
