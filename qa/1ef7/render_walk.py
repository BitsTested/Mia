"""Render the additive four-direction candidate at its native size inside Tk."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image, ImageGrab, ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import evaluate_desktop as desktop
from mia_character import DIRECTIONS, WIDTH, HEIGHT


def run(output):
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
                ticks=[]
                previous_callback=avatar.changed
                def note_render():
                    previous_callback()
                    if avatar.cycle.active:
                        ticks.append(time.perf_counter())
                avatar.changed=note_render
                try:
                    assert avatar.start(direction)
                    desktop.wait(root,lambda:len(ticks)>=len(frames)+1,seconds=5)
                    audit[direction]["observed_loop_ms"]=round((ticks[len(frames)]-ticks[0])*1000,3)
                    audit[direction]["observed_intervals_ms"]=[round((b-a)*1000,3) for a,b in zip(ticks,ticks[1:])]
                finally:
                    avatar.stop()
                    avatar.changed=previous_callback
                sheet=Image.new("RGB",(7*WIDTH,2*(HEIGHT+14)),"#272e3d")
                draw=ImageDraw.Draw(sheet)
                preview=[]
                for i,frame in enumerate(frames):
                    background=Image.new("RGBA",frame.size,"#272e3d" if i<7 else "#e8eaef")
                    slide=Image.alpha_composite(background,frame).convert("RGB")
                    x,y=i%7*WIDTH,i//7*(HEIGHT+14)
                    sheet.paste(slide,(x,y))
                    draw.text((x+4,y+HEIGHT),f"{i+1} {metadata['frames'][i][0]}",fill="white")
                    preview.append(slide)
                sheet.save(output/f"{direction}-contact.png")
                preview[0].save(output/f"{direction}-cycle.gif",save_all=True,append_images=preview[1:],
                                duration=metadata["ms"],loop=0)
            for exercise, hashes in original.items():
                if exercise not in DIRECTIONS:
                    for i, expected in enumerate(hashes):
                        frame=avatar.art.frame("gym",exercise,i,1)
                        assert hashlib.sha256(frame.tk.call(str(frame),"data","-format","png")).hexdigest()==expected
            assert avatar.set_reconstructed_walk(False)
            assert all(avatar.cycle.lengths[d]==10 for d in DIRECTIONS)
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
    run(Path(sys.argv[1]))
