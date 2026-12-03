"""Review-only extraction from the owner-supplied illustrated RGBA sheet.
Requires Pillow. Usage: python tools/extract_reference_poses.py SOURCE.png OUTPUT_DIRECTORY
Never writes to the shipped sprite tree. No new character anatomy is generated.
"""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw

SOURCE_SHA256 = "20ad6e4ab5fa53b69a9719ef3cf4c3490a9361d7a28b2d588d94ee3ba0006e07"
POSES = {
    'gym': (42, 800, 185, 1080),
    'business': (196, 800, 357, 1080),
    'casual': (364, 800, 509, 1080),
    'towel': (515, 800, 649, 1080),
    'change_00': (704, 800, 855, 1080),
    'change_01': (872, 800, 1048, 1080),
    'change_02': (1049, 800, 1204, 1080),
    'change_03': (1223, 800, 1400, 1080),
}
SIZE = (240, 280)
BASELINE = 266

def extract(source, box, effects=False):
    crop = source.crop(box).convert('RGBA')
    w, h = crop.size
    rgba = list(crop.getdata())
    remaining = {i for i,p in enumerate(rgba) if p[3] >= 100}
    groups = []
    while remaining:
        group = [remaining.pop()]
        for i in group:
            x,y = i%w,i//w
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    if 0<=x+dx<w and 0<=y+dy<h:
                        j=(y+dy)*w+x+dx
                        if j in remaining:
                            remaining.remove(j)
                            group.append(j)
        groups.append(group)
    if not groups:
        raise ValueError('Empty pose crop')
    main = max(groups,key=len)
    keep = set(main)
    if effects:
        for group in groups:
            if len(group)>=30:
                keep.update(group)
    crop.putdata([p if i in keep else (0,0,0,0) for i,p in enumerate(rgba)])
    b = crop.getbbox()
    if not b or b[0]==0 or b[1]==0 or b[2]==w or b[3]==h:
        raise ValueError(f'Pose touches crop boundary: {box}, {b}')
    bottom=max(i//w for i in main)+1
    feet=[i%w for i in main if i//w >= bottom-20]
    center=(min(feet)+max(feet)+1)//2
    dest=(SIZE[0]//2-center,BASELINE-bottom)
    if dest[0]+b[0]<1 or dest[1]+b[1]<1 or dest[0]+b[2]>=SIZE[0] or dest[1]+b[3]>=SIZE[1]:
        raise ValueError('Pose exceeds review canvas')
    frame=Image.new('RGBA',SIZE)
    frame.paste(crop,dest)
    return frame, {'crop':box,'retained_pixels':len(keep),'bbox':frame.getbbox(),'baseline':BASELINE}

def main(source_path, output):
    raw=source_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA256:
        raise ValueError('Reference source hash mismatch; review the exact image before changing crop coordinates')
    source=Image.open(source_path)
    if source.size!=(1448,1086) or source.mode!='RGBA':
        raise ValueError('Expected original 1448x1086 RGBA reference sheet')
    output=output.resolve()
    art_root=(Path(__file__).resolve().parent.parent/'assets').resolve()
    if output==art_root or art_root in output.parents:
        raise ValueError('Review output must be outside repository assets')
    output.mkdir(parents=True,exist_ok=True)
    frames={}; audit={}
    for name,box in POSES.items():
        frame,info=extract(source,box,effects=name in ('change_01','change_02'))
        frame.save(output/(name+'.png'))
        frames[name]=frame; audit[name]=info
    names=list(POSES)
    board=Image.new('RGB',(SIZE[0]*4,(SIZE[1]+30)*2),'#252932')
    draw=ImageDraw.Draw(board)
    for i,name in enumerate(names):
        x=(i%4)*SIZE[0];y=(i//4)*(SIZE[1]+30)
        board.paste(frames[name],(x,y),frames[name])
        draw.text((x+12,y+SIZE[1]+4),name,fill='white')
    board.save(output/'mia-wardrobe-candidate.png')
    order=['change_00','change_01','change_02','change_03']
    seq=[]
    for name in order:
        bg=Image.new('RGBA',SIZE,'#20242c');bg.alpha_composite(frames[name]);seq.append(bg.convert('RGB'))
    seq[0].save(output/'mia-change-preview.gif',save_all=True,append_images=seq[1:],duration=[650,260,260,1000],loop=0,disposal=2)
    (output/'audit.json').write_text(json.dumps({'source_sha256':SOURCE_SHA256,'scope':'review only; 8 source poses, four-frame outfit transition, not production replacement','frames':audit},indent=2),encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    main(a.source,a.output)
