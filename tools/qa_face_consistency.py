"""Owner-approved face promotion: verify live atlas and preserve every non-face pixel."""
from pathlib import Path
from hashlib import sha256
from PIL import Image, ImageDraw
import json
ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/"assets/sprites/character"
OUT=ROOT/"docs/visual-evidence/face-consistency"
W,H=112,176
POLY=((55,39),(58,36),(64,36),(67,39),(68,43),(68,47),(69,50),(67,54),(64,57),(59,56),(55,53),(52,49),(52,45))
OFFSETS=((-4,2),(-5,3),(-6,3),(-6,3),(-7,3),(-7,3),(-7,4),(-7,4),(-7,9),(-8,10),(-6,9),(-8,12),(-8,10),(-6,9),(-8,9),(-8,11),(-6,5),(-7,5),(-7,5),(-7,5),(-7,5),(-7,5),(-7,5),(-7,5))
def inside(x,y):
    result=False
    for i,(a,c) in enumerate(POLY):
        d,e=POLY[i-1]
        if (c>y)!=(e>y) and x<(d-a)*(y-c)/(e-c)+a: result=not result
    return result
def cell(sheet,i):
    x,y=i%8*W,i//8*H
    return sheet.crop((x,y,x+W,y+H))
def main():
    original=Image.open(OUT/"gym-arm-before.png").convert("RGBA")
    candidate=Image.open(OUT/"gym-arm-face-candidate.png").convert("RGBA")
    donor=cell(Image.open(ART/"gym-registered-exercises.png").convert("RGBA"),8)
    assert sha256((OUT/"gym-arm-before.png").read_bytes()).hexdigest()=="7d786c172754a04c934fb7fa8179056c2bd956e80986ab28b1ead0405b8f6ef0"
    assert (ART/"gym-arm-approved.png").read_bytes()==(OUT/"gym-arm-face-candidate.png").read_bytes(), "Live atlas must match the owner-approved candidate exactly"
    assert sha256((ART/"gym-arm-approved.png").read_bytes()).hexdigest()=="fb948c44602e5a697c64b1786ab9b9566e14b43792810d275e21336d7f87219c"
    assert original.size==candidate.size==(896,528)
    mask={(x,y) for y in range(35,59) for x in range(50,72) if inside(x+.5,y+.5) and donor.getpixel((x,y))[3]==255}
    assert len(mask)==266
    total=0
    report=[]
    for i,(dx,dy) in enumerate(OFFSETS):
        a,b=cell(original,i),cell(candidate,i)
        assert a.getchannel("A").tobytes()==b.getchannel("A").tobytes(),i
        expected=a.copy()
        for x,y in mask:
            q=(x+dx,y+dy)
            prev=a.getpixel(q); new=donor.getpixel((x,y))
            if prev[3]!=255: continue
            edge=any(not inside(x+.5+ox,y+.5+oy) for ox,oy in ((-1,0),(1,0),(0,-1),(0,1)))
            expected.putpixel(q,tuple((prev[k]+new[k]+1)//2 for k in range(3))+(255,) if edge else new)
        assert expected.tobytes()==b.tobytes(),(i,"Non-face or incorrect donor pixels")
        changed=sum(p!=q for p,q in zip(a.getdata(),b.getdata()))
        assert changed>0
        total+=changed
        report.append({"frame":i+1,"changed_rgb_pixels":changed,"offset":[dx,dy]})
    assert total==6369
    for row in range(3):
        assert len({cell(candidate,row*8+i).tobytes() for i in range(8)})==8
    print(json.dumps({"frames":24,"changed_rgb_pixels":total,"alpha_changes":0,"frames_report":report},indent=2))
    # Contact sheet covers every active animation with direction-appropriate heads.
    registered=Image.open(ART/"gym-registered.png").convert("RGBA")
    exercises=Image.open(ART/"gym-registered-exercises.png").convert("RGBA")
    front=Image.open(ART/"gym-gba.png").convert("RGBA")
    assert sha256((ART/"gym-gba.png").read_bytes()).hexdigest()=="586811aa458606113941c3fdd10dc1d22069e2835a0c21c8b776e0e62637857c"
    front_frames=[cell(front,i) for i in range(20,26)]
    unique_front=len({f.tobytes() for f in front_frames})
    assert unique_front>=2, "Historical front walk must contain motion"
    print(json.dumps({"front_slots":6,"unique_front_poses":unique_front,"frame_ms":140}))
    preview=Image.new("RGBA",(6*W,H),(0,0,0,0))
    for i,frame in enumerate(front_frames):
        preview.paste(frame,(i*W,0))
    preview.save(OUT/"original-front-walk-0.7.2.png")
    front_frames[0].save(OUT/"original-front-walk-0.7.2.gif",save_all=True,append_images=front_frames[1:],duration=140,loop=0,disposal=2)
    squat=Image.open(ART/"gym-squats-anime.png").convert("RGBA")
    assert sha256((ART/"gym-squats-anime.png").read_bytes()).hexdigest()=="158c1a3ed0c0bf6cf87a3c8ca3a31bb14b5dc8d0d9d064c3042efae49ded6674"
    assert squat.size==(896,176)
    squat_frames=[cell(squat,i) for i in range(8)]
    assert len({f.tobytes() for f in squat_frames})==8
    for f in squat_frames:
        x0,y0,x1,y1=f.getbbox()
        assert 0<x0<x1<W and 0<y0<y1==170<H
        assert f.getpixel((0,0))[3]==0
    squat_frames[0].save(OUT/"anime-squat-runtime.gif",save_all=True,append_images=squat_frames[1:],duration=150,loop=0,disposal=2)
    curl=Image.open(ART/"gym-curls-anime.png").convert("RGBA")
    assert sha256((ART/"gym-curls-anime.png").read_bytes()).hexdigest()=="68875dfd18854f6049a61c3f6492a1e6992c5498b2e8335a9a3e2e79eb3b50a5"
    assert curl.size==(896,176)
    curl_frames=[cell(curl,i) for i in range(8)]
    assert len({f.tobytes() for f in curl_frames})==8
    for f in curl_frames:
        x0,y0,x1,y1=f.getbbox()
        assert 0<x0<x1<W and 0<y0<y1==170<H
        assert f.getpixel((0,0))[3]==0
    curl_frames[0].save(OUT/"anime-curl-runtime.gif",save_all=True,append_images=curl_frames[1:],duration=150,loop=0,disposal=2)
    lateral=Image.open(ART/"gym-lateral-anime.png").convert("RGBA")
    assert sha256((ART/"gym-lateral-anime.png").read_bytes()).hexdigest()=="2b01895081ab2a11306d653ffa4431bc7bec09e2ca6e017eb0398d3417083655"
    assert lateral.size==(896,176)
    frames=[cell(lateral,i) for i in range(8)]
    assert len({f.tobytes() for f in frames})==8
    for f in frames:
        x0,y0,x1,y1=f.getbbox()
        assert 0<x0<x1<W and 0<y0<y1==170<H
        assert f.getpixel((0,0))[3]==0
    frames[0].save(OUT/"anime-lateral-runtime.gif",save_all=True,append_images=frames[1:],duration=150,loop=0,disposal=2)
    triceps=Image.open(ART/"gym-triceps-anime.png").convert("RGBA")
    assert sha256((ART/"gym-triceps-anime.png").read_bytes()).hexdigest()=="908f298cb58d7f4ea095094976b5d2359ba5fe57fa3cc0f32c476e178e07ea12"
    assert triceps.size==(896,176)
    frames=[cell(triceps,i) for i in range(8)]
    assert len({f.tobytes() for f in frames})==8
    for f in frames:
        x0,y0,x1,y1=f.getbbox()
        assert 0<x0<x1<W and 0<y0<y1==170<H
        assert f.getpixel((0,0))[3]==0
    frames[0].save(OUT/"anime-triceps-runtime.gif",save_all=True,append_images=frames[1:],duration=150,loop=0,disposal=2)
    cycling=Image.open(ART/"gym-cycling-anime.png").convert("RGBA")
    assert sha256((ART/"gym-cycling-anime.png").read_bytes()).hexdigest()=="f39fdc3f92d412547e55810dc1510408309186a3b958b36565c6f7bc7042a12a"
    assert cycling.size==(896,176)
    cycling_frames=[cell(cycling,i) for i in range(8)]
    assert len({f.tobytes() for f in cycling_frames})==8
    for f in cycling_frames:
        assert f.getbbox()==(6,12,106,170), f.getbbox()
        assert f.getpixel((0,0))[3]==0
    cycling_frames[0].save(OUT/"anime-cycling-runtime.gif",save_all=True,append_images=cycling_frames[1:],duration=150,loop=0,disposal=2)
    from PIL import ImageSequence
    idle=Image.open(ART/"gym-idle-anime.png").convert("RGBA")
    assert sha256((ART/"gym-idle-anime.png").read_bytes()).hexdigest()=="4963a33bf6e67d8dff6a424a2ea77e64d1f9a9eaab0de1147893bd336a4311d9"
    assert idle.size==(896,352)
    source=ROOT/"docs/visual-evidence/animation-candidates-0.8.3/mia-idle-owner-approved.gif"
    assert sha256(source.read_bytes()).hexdigest()=="64662e3b3dfe31664cf49894d3084154dec2db2e80f09af5e7fb4ed8d005281f"
    approved=[f.convert("RGBA") for f in ImageSequence.Iterator(Image.open(source))]
    idle_frames=[cell(idle,i) for i in range(12)]
    assert len(approved)==len({f.tobytes() for f in idle_frames})==12
    for f,a in zip(idle_frames,approved):
        assert f.tobytes()==a.tobytes()
        x0,y0,x1,y1=f.getbbox()
        assert 0<x0<x1<W and 124<=y1-y0<=127 and y1==170
    assert all(cell(idle,i).getbbox() is None for i in range(12,16))
    clips=[("Idle",idle,range(12)),("Speaking",registered,range(4,20)),("Front",front,range(20,26)),("Rear",registered,range(32,44)),("Left",registered,range(44,56)),("Right",registered,range(56,68)),("Curls",curl,range(8)),("Triceps",triceps,range(8)),("Lateral raises",lateral,range(8)),("Squats",squat,range(8)),("Cycling",cycling,range(8))]
    rows=sum((len(ids)+7)//8 for _,_,ids in clips)
    sheet=Image.new("RGB",(8*W,rows*(H+18)),"#263041")
    draw=ImageDraw.Draw(sheet); row=0
    for name,atlas,ids in clips:
        for j,i in enumerate(ids):
            x=j%8*W; y=(row+j//8)*(H+18)
            sprite=cell(atlas,i); sheet.paste(sprite,(x,y),sprite)
            draw.text((x+4,y+H),f"{name} {j+1}",fill="white")
        row+=(len(ids)+7)//8
    sheet.save(OUT/"all-active-animations-review.png")
if __name__=="__main__": main()
