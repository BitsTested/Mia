"""Pinned illustrated side walk strip and independent shoe/atlas QA."""
from hashlib import sha256
from math import cos, sin, floor
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
W,H = 112,176
SIDE = ROOT / "tools/art/side-walk-registered.png"
SIDE_SHA = "2bc0f3d46af22402f3525166fa5a58d68ca548a9c5d161d816170444d1427d4b"
DONOR = ROOT / "docs/visual-evidence/spritework-0.8.2/walk-art-candidate.png"
DONOR_SHA = "c1fbb895515d383d5f58f001d6c25da37d988be8d2f29ace992cb448c55919bd"
UNTOUCHED_RGBA_SHA = "e6d903f8c841c6a05f6843ba470f2a270fe3cfc678e1bcabd361f8adf6a742b1"
STRIDE = (17,11,5,-2,-9,-16,-18,-13,-5,4,12,17)
LIFT = (0,0,0,0,0,0,3,9,13,12,7,2)
ANGLE = (0,0,0,0,0,0,.18,.26,.1,-.05,-.12,-.08)
OUTLINE = ((74,144),(83,143),(88,149),(104,150),(106,163),(99,171),(74,171),(68,162),(70,150))

def checked_png(path, digest):
    assert sha256(path.read_bytes()).hexdigest() == digest, path
    with Image.open(path) as image:
        return image.convert("RGBA")

def side_walk_frames():
    sheet = checked_png(SIDE, SIDE_SHA)
    assert sheet.size == (12*W,2*H)
    return {(direction,i):sheet.crop((i*W,row*H,(i+1)*W,(row+1)*H))
            for row,direction in enumerate(("left","right")) for i in range(12)}

def in_poly(x,y):
    inside=False
    for a,b in zip(OUTLINE,OUTLINE[-1:]+OUTLINE[:-1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside=not inside
    return inside

def check_side_walk(active):
    source=side_walk_frames()
    donor=checked_png(DONOR,DONOR_SHA).crop((0,3*H,W,4*H))
    dp=donor.load()
    minima=[10**9]*4
    for direction,root in (("left",55),("right",60)):
        unique=set()
        for phase in range(12):
            frame=active[direction,phase]
            assert frame.tobytes()==source[direction,phase].tobytes(),(direction,phase,"wrong cell")
            unique.add(frame.tobytes())
            alpha=frame.getchannel("A")
            assert alpha.getbbox()[3]==171,(direction,phase,"ground line")
            fp=frame.load()
            support_count=0
            for leg,k,off,shade in (("near",phase,2,1),("far",(phase+6)%12,-2,.82)):
                ax,ay=root+STRIDE[k]+off,151-LIFT[k]
                c,s=cos(ANGLE[k]),sin(ANGLE[k])
                visible=small3=small4=bottom=0
                for y in range(100,H):
                    for x in range(W):
                        dx,dy=x-ax,y-ay
                        xx=floor(80+dx*c+dy*s+.5)
                        yy=floor(150-dx*s+dy*c+.5)
                        if not (0<=xx<W and 153<=yy<H and in_poly(xx+.5,yy+.5)):
                            continue
                        v=dp[xx,yy]
                        if not v[3]: continue
                        rx=W-1-x if direction=="left" else x
                        expected=tuple(floor(v[j]*shade+.5) for j in range(3))+(255,)
                        if fp[rx,y]==expected:
                            visible+=1
                            bottom+=yy>=162
                            small3+=(rx%3==0 and y%3==0)
                            small4+=(rx%4==0 and y%4==0)
                assert visible>=150 and small3>=12 and small4>=8,(direction,phase,leg,visible,small3,small4)
                if LIFT[k]==0:
                    support_count+=1
                    assert bottom>=45,(direction,phase,leg,"support sole obscured")
                minima=[min(a,b) for a,b in zip(minima,(visible,small3,small4,bottom))]
            assert support_count==1,(direction,phase,"alternating support")
        assert len(unique)==12,direction
    # Verify every other registered atlas cell (including unused padding) is pixel-identical.
    atlas=ROOT/"assets/sprites/character/gym-registered.png"
    with Image.open(atlas) as image:
        rgba=image.convert("RGBA")
    digest=sha256()
    for i in range((rgba.width//W)*(rgba.height//H)):
        if 44<=i<68: continue
        x,y=(i%8)*W,(i//8)*H
        digest.update(rgba.crop((x,y,x+W,y+H)).tobytes())
    assert digest.hexdigest()==UNTOUCHED_RGBA_SHA,"Non-side artwork changed"
    print("Side walk: 24 unique, alternate support, both shoes visible, non-side cells preserved. Minimum visible counts:",minima)
