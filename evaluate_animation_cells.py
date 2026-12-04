"""Exhaustive *structural* audit and labeled visual review sheets.
Requires Pillow only on the QA runner, not the installed desktop application.
Edge contact is flagged, not automatically called a defect: a room or a barbell
may intentionally meet the canvas boundary. Visual/anatomical approval is manual.
"""
from pathlib import Path
from io import BytesIO
import hashlib
import json
import sys
from PIL import Image, ImageDraw
from mia_character import (OUTFITS, FRAMES, GBA_FRAMES, GBA_ASSET, GBA_INDEX,
    GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256, DIRECTIONS, COLUMNS, WIDTH, HEIGHT,
    EXERCISE_ASSET, EXERCISE_FRAMES, EXERCISE_SHA256, sheet_path, automatic_activities, QUARANTINED_ACTIVITIES)
from mia_atlas_cleanup import clean_atlas

def audit_sheet(name, sheet, frames, directory, upgraded=False):
    rows=(len(frames)+COLUMNS-1)//COLUMNS
    assert sheet.size==(COLUMNS*WIDTH,rows*HEIGHT), (name,sheet.size)
    sheet=sheet.convert("RGBA")
    cell_w,cell_h=WIDTH+16,HEIGHT+26
    board=Image.new("RGB",(COLUMNS*cell_w,rows*cell_h),"#20242a")
    draw=ImageDraw.Draw(board)
    report=[]
    for n,(clip,index) in enumerate(frames):
        x,y=n%COLUMNS*WIDTH,n//COLUMNS*HEIGHT
        cell=sheet.crop((x,y,x+WIDTH,y+HEIGHT))
        alpha=cell.getchannel("A")
        bounds=alpha.getbbox()
        assert bounds is not None,(name,clip,index,"Blank animation frame")
        touches=[side for side,hit in zip(("left","top","right","bottom"),
                    (bounds[0]==0,bounds[1]==0,bounds[2]==WIDTH,bounds[3]==HEIGHT)) if hit]
        px,py=n%COLUMNS*cell_w,n//COLUMNS*cell_h
        draw.rectangle((px+2,py+2,px+cell_w-3,py+HEIGHT+4),fill="#30343a")
        board.paste(cell,(px+8,py+4),cell)
        eligible=clip in automatic_activities("gym",True) if upgraded else (
            name!="gym" and clip in automatic_activities(name,False))
        color="#e7cc85" if touches else "#b9c2d2"
        draw.text((px+5,py+HEIGHT+9),f"{n:03d} {clip[:14]}:{index}",fill=color)
        report.append({"frame":n,"clip":clip,"index":index,"bbox":bounds,
                       "edge_contact":touches,"automatic_thinking":eligible})
    for n in range(len(frames),rows*COLUMNS):
        x,y=n%COLUMNS*WIDTH,n//COLUMNS*HEIGHT
        assert sheet.crop((x,y,x+WIDTH,y+HEIGHT)).getchannel("A").getbbox() is None, (name,n,"Unexpected trailing art")
    board.save(directory/(name+".png"))
    return report

def main():
    directory=Path(sys.argv[1] if len(sys.argv)>1 else "animation-audit")
    directory.mkdir(parents=True,exist_ok=True)
    report={"scope":"Every shipped cell; automated geometry and visibility only. Contact sheets require visual review.","sheets":{}}
    for outfit in OUTFITS:
        with Image.open(sheet_path(outfit)) as sheet:
            report["sheets"][outfit]=audit_sheet(outfit,sheet,FRAMES,directory)
    cleaned,removed=clean_atlas(GBA_ASSET.read_bytes(),WIDTH,HEIGHT,list(GBA_INDEX.values()))
    with Image.open(BytesIO(cleaned)) as sheet:
        report["sheets"]["gym-gba"]=audit_sheet("gym-gba",sheet,GBA_FRAMES,directory,True)
    runtime = GBA_RUNTIME_ASSET.read_bytes()
    assert hashlib.sha256(runtime).hexdigest() == GBA_RUNTIME_SHA256
    with Image.open(BytesIO(runtime)) as sheet:
        frames = audit_sheet("gym-runtime", sheet, GBA_FRAMES, directory, True)
        unique = {}
        for clip in (*DIRECTIONS, "jogging"):
            slots = [record["frame"] for record in frames if record["clip"] == clip]
            cells = set()
            for slot in slots:
                x, y = slot % COLUMNS * WIDTH, slot // COLUMNS * HEIGHT
                cells.add(sheet.crop((x, y, x + WIDTH, y + HEIGHT)).tobytes())
            unique[clip] = len(cells)
            assert len(cells) == len(slots), (clip, "Repeated runtime motion beat")
        report["reconciled_atlas"] = {"sha256": GBA_RUNTIME_SHA256, "frames": frames,
                                      "unique_motion_frames": unique}
    exercises = EXERCISE_ASSET.read_bytes()
    assert hashlib.sha256(exercises).hexdigest() == EXERCISE_SHA256
    with Image.open(BytesIO(exercises)) as sheet:
        frames = audit_sheet("gym-exercises", sheet, EXERCISE_FRAMES, directory, True)
    assert all(not frame["edge_contact"] for frame in frames)
    report["exercise_atlas"] = {"sha256": EXERCISE_SHA256, "frames": frames}
    report["removed_edge_pixels"]=removed
    report["total_frames"]=sum(map(len,report["sheets"].values()))
    report["edge_contact_count"]=sum(bool(frame["edge_contact"]) for cells in report["sheets"].values() for frame in cells)
    report["quarantined_automatic_clips"]=sorted(QUARANTINED_ACTIVITIES)
    (directory/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"Animation cell audit: {report['total_frames']} nonempty frames across {len(report['sheets'])} atlases; {report['edge_contact_count']} edge-contact flags (review, not verdict).")
    print(f"Exercise review atlas: {len(EXERCISE_FRAMES)} isolated cell bounds.")
    print("Cleaned edge pixels by frame:",removed)

if __name__=="__main__":
    main()
