"""Render the additive four-direction candidate at its native size inside Tk."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image, ImageChops, ImageGrab, ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import evaluate_desktop as desktop
from mia_character import DIRECTIONS, WIDTH, HEIGHT


def run(output, cycles=3, rates=(1,), capture_walk=False):
    import tkinter as tk
    output.mkdir(parents=True,exist_ok=True)
    audit={}
    ui = desktop.ui
    worker = ui.Worker
    with TemporaryDirectory() as tmp:
        fixture=Path(tmp)/"walking.sqlite3"
        ui.Worker=lambda:worker(lambda:desktop.DesktopSession(fixture,desktop.Model(),desktop.Speech()))
        root=tk.Tk()
        app=None
        try:
            app=ui.App(root,check_on_start=False)
            desktop.wait(root,lambda:not app.busy and "Owner" in app.profile_names)
            app.profile.set("Owner")
            app.choose_profile()
            desktop.wait(root,lambda:not app.busy)
            avatar=app.avatar
            original={}
            for d in (*DIRECTIONS,"curls","lateral_raises","triceps","squats","cycling"):
                count=avatar.cycle.lengths[d]
                original[d]=[]
                for phase in range(count):
                    frame=avatar.art.frame("gym",d,phase,1)
                    original[d].append(hashlib.sha256(frame.tk.call(str(frame),"data","-format","png")).hexdigest())
            assert sum(len(original[d]) for d in DIRECTIONS)==40
            assert sum(len(p) for d,p in original.items() if d not in DIRECTIONS)==44
            assert avatar.set_reconstructed_walk(True)
            avatar.divisor=1
            for direction in DIRECTIONS:
                assert avatar.start(direction)
                avatar.clear_timer()
                metadata=avatar.art.walk_1ef7_clips[direction]
                frames=[]
                captured=False
                clock=time.perf_counter()
                for i,(kind,source_index) in enumerate(metadata["frames"]):
                    assert avatar.cycle.phase==i
                    root.update_idletasks()
                    frame=avatar.image
                    encoded=frame.tk.call(str(frame),"data","-format","png")
                    assert (frame.width(),frame.height())==(WIDTH,HEIGHT)
                    if kind=="original":
                        assert hashlib.sha256(encoded).hexdigest()==original[direction][source_index]
                    from io import BytesIO
                    with Image.open(BytesIO(encoded)) as image:
                        frames.append(image.convert("RGBA"))
                    if kind=="addition" and not captured:
                        root.update()
                        x,y=root.winfo_rootx(),root.winfo_rooty()
                        ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(output/f"{direction}-application.png")
                        captured=True
                    avatar.cycle.advance()
                    avatar.render()
                assert avatar.cycle.phase==0
                audit[direction]={"frames":len(frames),"native_size":[WIDTH,HEIGHT],
                                  "scheduled_ms":metadata["ms"],"wrap_ms":sum(metadata["ms"]),
                                  "native_render_and_capture_ms":round((time.perf_counter()-clock)*1000,3)}
                avatar.stop()
                avatar.cycle.next_contact[direction]=0
                previous_callback=avatar.changed
                audit[direction]["playback"]={}
                for rate in rates:
                    ticks=[]
                    intervals=metadata["ms"]
                    avatar.cycle.next_contact[direction]=0
                    metadata["ms"]=[ms*rate for ms in intervals]

                    def note_render():
                        previous_callback()
                        if avatar.cycle.active:
                            ticks.append(time.perf_counter())

                    avatar.changed=note_render
                    try:
                        cpu_started=time.process_time()
                        assert avatar.start(direction)
                        desktop.wait(root,lambda:len(ticks)>=cycles*len(frames)+1,
                                     seconds=cycles*1.2*rate+5)
                        limit=cycles*len(frames)
                        observed=[round((ticks[(n+1)*len(frames)]-ticks[n*len(frames)])*1000,3)
                                  for n in range(cycles)]
                        assert avatar.cycle.direction==direction
                        assert avatar.activity_ticks>=limit
                        assert all(abs(ms-1200*rate)<120 for ms in observed)
                        audit[direction]["playback"][str(rate)]={
                            "target_cycle_ms":1200*rate,
                            "observed_loops_ms":observed,
                            "observed_intervals_ms":[round((b-a)*1000,3)
                                for a,b in zip(ticks[:limit],ticks[1:limit+1])],
                            "cpu_ms":round((time.process_time()-cpu_started)*1000,3),
                            "cached_frames":len(avatar.art.frames),
                        }
                    finally:
                        avatar.stop()
                        avatar.changed=previous_callback
                        metadata["ms"]=intervals
                    assert not avatar.cycle.active and avatar.timer is None
                    assert avatar.state()[1]=="idle"
                audit[direction]["start_direction_and_stop"]=True
                if capture_walk:
                    captures=[]
                    avatar.cycle.next_contact[direction]=0
                    assert avatar.start(direction)
                    avatar.clear_timer()
                    for _ in frames:
                        root.update_idletasks()
                        x=max(root.winfo_rootx()+144,avatar.label.winfo_rootx()+avatar.label.winfo_width()//2)
                        y=avatar.label.winfo_rooty()+avatar.label.winfo_height()//2
                        captures.append(ImageGrab.grab(bbox=(x-144,y-98,x+144,y+98)))
                        avatar.cycle.advance()
                        avatar.render()
                    avatar.stop()
                    captures[0].save(output/f"{direction}-in-app.gif",save_all=True,
                                     append_images=captures[1:],duration=metadata["ms"],loop=0)
                columns=(len(frames)+1)//2
                sheet=Image.new("RGB",(columns*WIDTH,2*(HEIGHT+14)),"#272e3d")
                draw=ImageDraw.Draw(sheet)
                preview=[]
                for i,frame in enumerate(frames):
                    background=Image.new("RGBA",frame.size,"#272e3d" if i<columns else "#e8eaef")
                    slide=Image.alpha_composite(background,frame).convert("RGB")
                    x,y=i%columns*WIDTH,i//columns*(HEIGHT+14)
                    sheet.paste(slide,(x,y))
                    draw.text((x+4,y+HEIGHT),f"{i+1} {metadata['frames'][i][0]}",fill="white")
                    preview.append(Image.alpha_composite(Image.new("RGBA",frame.size,"#272e3d"),frame).convert("RGB"))
                sheet.save(output/f"{direction}-contact.png")
                # One palette and one background for the whole loop. Light
                # backgrounds in the contact sheet are for halo inspection.
                palette_atlas=Image.new("RGB",(len(preview)*WIDTH,HEIGHT))
                for i,frame in enumerate(preview):
                    palette_atlas.paste(frame,(i*WIDTH,0))
                palette=palette_atlas.quantize(colors=256)
                indexed=[frame.quantize(palette=palette,dither=Image.Dither.NONE) for frame in preview]
                gif=output/f"{direction}-cycle.gif"
                indexed[0].save(gif,save_all=True,append_images=indexed[1:],
                                duration=metadata["ms"],loop=0,optimize=False)
                with Image.open(gif) as decoded:
                    assert decoded.n_frames==len(frames) and decoded.info["loop"]==0
                    for i,duration in enumerate(metadata["ms"]):
                        decoded.seek(i)
                        assert decoded.info["duration"]==duration
                        assert ImageChops.difference(decoded.convert("RGB"),indexed[i].convert("RGB")).getbbox() is None
                bounds=[frame.getchannel("A").getbbox() for frame in frames]
                changes=[]
                for i,frame in enumerate(frames):
                    difference=ImageChops.difference(preview[i-1],preview[i]).convert("L")
                    changes.append(sum(difference.histogram()[16:]))
                audit[direction]["wrap"]={"end_bbox":bounds[-1],"start_bbox":bounds[0],
                    "wrap_changed_pixels":changes[0],"internal_changed_pixels":changes[1:]}
                seam=Image.new("RGB",(4*WIDTH,HEIGHT+18),"#272e3d")
                seam_labels=("second-to-last","last","first","second")
                for slot, i in enumerate((-2,-1,0,1)):
                    seam.paste(preview[i],(slot*WIDTH,0))
                    ImageDraw.Draw(seam).text((slot*WIDTH+4,HEIGHT+2),seam_labels[slot],fill="white")
                seam.save(output/f"{direction}-seam.png")
            for exercise, hashes in original.items():
                if exercise not in DIRECTIONS:
                    for i, expected in enumerate(hashes):
                        frame=avatar.art.frame("gym",exercise,i,1)
                        assert hashlib.sha256(frame.tk.call(str(frame),"data","-format","png")).hexdigest()==expected
            assert avatar.set_reconstructed_walk(False)
            assert all(avatar.cycle.lengths[d]==10 for d in DIRECTIONS)
            for direction in DIRECTIONS:
                for index, expected in enumerate(original[direction]):
                    frame=avatar.art.frame("gym",direction,index,1)
                    assert hashlib.sha256(frame.tk.call(str(frame),"data","-format","png")).hexdigest()==expected
        finally:
            ui.Worker=worker
            if app is not None:
                app.close()
                desktop.wait(root,lambda:not app.worker.thread.is_alive(),seconds=20)
            try:
                root.destroy()
            except tk.TclError:
                pass
    (output/"native-audit.json").write_text(json.dumps(audit,indent=2)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--half", action="store_true")
    parser.add_argument("--capture-walk", action="store_true")
    args=parser.parse_args()
    run(args.output, args.cycles, (1,2) if args.half else (1,), args.capture_walk)
