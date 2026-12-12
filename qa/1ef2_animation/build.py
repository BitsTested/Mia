"""Offline additive midpoint artwork from the exact live 0.8.4 atlas.
No generative redraw, blending of faces, resizing, mirroring or original-cell edits.
V2 repairs the visibly torn V1 limbs using alpha-aware inverse warping and silhouette consistency.
Optical-flow interpolation is a review candidate, not accepted artwork.
"""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import cv2
import numpy as np
from PIL import Image,ImageDraw
import mia_animation_084 as base
import mia_walk_1ef2 as candidate
from mia_character import WIDTH,HEIGHT,COLUMNS,DIRECTIONS

OUT=Path("docs/roadmaps/evidence/092-1ec/1ef2-walk-v2")
OUT.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1)
gridx,gridy=np.meshgrid(np.arange(WIDTH,dtype=np.float32),np.arange(HEIGHT,dtype=np.float32))

def cell(atlas,slot):
    x,y=slot%COLUMNS*WIDTH,slot//COLUMNS*HEIGHT
    return atlas.crop((x,y,x+WIDTH,y+HEIGHT))

def grey(p):
    p=p.astype(np.float32)
    rgb=(p[:,:,:3]*(p[:,:,3:4]/255)).astype(np.uint8)
    return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)

def warped(p,flow):
    # Solve the source-to-midpoint inverse map rather than evaluating flow
    # once at the wrong coordinate. Transport premultiplied color and alpha.
    x,y=gridx.copy(),gridy.copy()
    for _ in range(6):
        delta=cv2.remap(flow,x,y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
        x=.35*x+.65*(gridx-.5*delta[:,:,0])
        y=.35*y+.65*(gridy-.5*delta[:,:,1])
    q=p.astype(np.float32)/255
    q[:,:,:3]*=q[:,:,3:4]
    return cv2.remap(q,x,y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)

def midpoint(a,b):
    A,B=np.asarray(a),np.asarray(b)
    # DIS estimates motion with spatial propagation and variational refinement.
    flow=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    f=flow.calc(grey(A),grey(B),None)
    g=flow.calc(grey(B),grey(A),None)
    wa,wb=warped(A,f),warped(B,g)
    aa,ab=wa[:,:,3],wb[:,:,3]
    ma,mb=aa>.35,ab>.35
    lower=np.indices(ma.shape)[0]>=82
    overlap=np.count_nonzero(ma&mb&lower)/max(1,np.count_nonzero((ma|mb)&lower))
    if overlap<.48:
        return a.copy(),"low_correspondence_fallback"
    # Where motion agrees, blend premultiplied colors; at boundaries use
    # the dominant source to avoid faint duplicate limbs/edge ghosts.
    total=aa+ab
    ca=np.divide(wa[:,:,:3],aa[:,:,None],out=np.zeros_like(wa[:,:,:3]),where=aa[:,:,None]>1e-6)
    cb=np.divide(wb[:,:,:3],ab[:,:,None],out=np.zeros_like(wb[:,:,:3]),where=ab[:,:,None]>1e-6)
    rgb=np.divide(wa[:,:,:3]+wb[:,:,:3],total[:,:,None],out=np.zeros_like(ca),where=total[:,:,None]>1e-6)
    dominant=np.where((aa>=ab)[:,:,None],ca,cb)
    agree=(ma&mb)[:,:,None]
    rgb=np.where(agree,rgb,dominant)
    alpha=np.maximum(aa,ab)
    # Remove thin isolated fragments and close tiny transport holes, not
    # genuine gaps between the legs. Only new lower-body pixels are touched.
    mask=(alpha>.35).astype(np.uint8)
    closed=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    holes=(closed>0)&(mask==0)&lower
    rgb8=np.clip(np.round(rgb*255),0,255).astype(np.uint8)
    if holes.any():
        rgb8=cv2.inpaint(rgb8,holes.astype(np.uint8),2,cv2.INPAINT_TELEA)
        alpha[holes]=1
    count,labels,stats,_=cv2.connectedComponentsWithStats((alpha>.15).astype(np.uint8),connectivity=8)
    for i in range(1,count):
        if stats[i,cv2.CC_STAT_AREA]<=6 and stats[i,cv2.CC_STAT_TOP]>=82:
            alpha[labels==i]=0
    result=np.dstack((rgb8,np.clip(np.round(alpha*255),0,255).astype(np.uint8)))
    # Exactly retain the original face and upper hair; no crossfade there.
    result[:82]=A[:82]
    result[result[:,:,3]==0]=0
    im=Image.fromarray(result,"RGBA")
    aa,bb=a.getchannel("A").getbbox(),b.getchannel("A").getbbox()
    box=im.getchannel("A").getbbox()
    if box is None:return a.copy(),"empty_fallback"
    area=lambda p:int(np.count_nonzero(np.asarray(p)[:,:,3]))
    if (any(box[i]<min(aa[i],bb[i])-5 or box[i]>max(aa[i],bb[i])+5 for i in range(4)) or
            not .80*min(area(a),area(b))<=area(im)<=1.20*max(area(a),area(b))):
        return a.copy(),"geometry_fallback"
    return im,"interpolated" if im.tobytes() not in (a.tobytes(),b.tobytes()) else "duplicate"

def preview(frames,direction):
    canvas=Image.new("RGB",(5*WIDTH,4*(HEIGHT+18)),(32,37,46))
    draw=ImageDraw.Draw(canvas)
    for i,im in enumerate(frames):
        x,y=i%5*WIDTH,i//5*(HEIGHT+18)
        canvas.paste(im,(x,y),im)
        draw.text((x+4,y+HEIGHT),f"{i:02d} "+("original" if i%2==0 else "midpoint"),fill=(235,235,235))
    canvas.save(OUT/(direction+"-sequence.png"))
    # Preview GIF is for review only; runtime uses transparent source PNG.
    gif=[]
    for im in frames:
        bg=Image.new("RGB",im.size,(32,37,46));bg.paste(im,mask=im.getchannel("A"));gif.append(bg)
    gif[0].save(OUT/(direction+"-cycle.gif"),save_all=True,append_images=gif[1:],duration=60,loop=0)

def main():
    raw=base.ASSET.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==base.ATLAS_SHA256
    atlas=Image.open(base.ASSET).convert("RGBA")
    dest=Image.new("RGBA",(COLUMNS*WIDTH,10*HEIGHT))
    rows=[]
    for d in DIRECTIONS:
        originals=[cell(atlas,s) for s in base.SLOTS[d]]
        frames=[]
        for i,a in enumerate(originals):
            b=originals[(i+1)%len(originals)]
            im,status=midpoint(a,b)
            assert im.size==a.size==(WIDTH,HEIGHT)
            assert im.crop((0,0,WIDTH,82)).tobytes()==a.crop((0,0,WIDTH,82)).tobytes()
            frames.extend((a,im))
            rows.append({"direction":d,"original":i,"next_original":(i+1)%len(originals),"midpoint":status,
                         "original_bbox":a.getchannel("A").getbbox(),"midpoint_bbox":im.getchannel("A").getbbox(),
                         "original_sha256":hashlib.sha256(a.tobytes()).hexdigest(),
                         "midpoint_sha256":hashlib.sha256(im.tobytes()).hexdigest()})
        assert len(frames)==20
        for i,im in enumerate(frames):
            slot=candidate.SLOTS[d][i];x,y=slot%COLUMNS*WIDTH,slot//COLUMNS*HEIGHT
            dest.paste(im,(x,y))
            if i%2==0:assert cell(dest,slot).tobytes()==originals[i//2].tobytes()
        preview(frames,d)
    # A review atlas must contain genuinely new frames, not merely double a hold.
    count=sum(r["midpoint"]=="interpolated" for r in rows)
    assert count>=24, f"Too few genuine inbetweens: {count}"
    dest.save(candidate.ASSET,optimize=True)
    report={"base_sha256":base.ATLAS_SHA256,"atlas_sha256":hashlib.sha256(candidate.ASSET.read_bytes()).hexdigest(),
            "dimensions":list(dest.size),"frame_count":80,"original_cells_preserved":40,
            "interpolated_distinct":count,"fallback_or_duplicate":40-count,"frame_ms":60,
            "original_cycle_ms":1200,"candidate_cycle_ms":1200,"rows":rows,
            "opencv_version":cv2.__version__,"method":"V2 DIS bidirectional inverse warp, premultiplied alpha, bounded correspondence and hole repair",
            "scope":"Opt-in review only; no visual acceptance."}
    candidate.MANIFEST.write_text(json.dumps(report,indent=2),encoding="utf8")
    (OUT/"frame-audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"}),flush=True)

if __name__=="__main__":main()
