"""Lightweight four-direction avatar: one random direction per processing turn."""
import base64
import random
from mia_wardrobe import WardrobeCycle, CLOTHES, dress_pixel
from pathlib import Path
from time import monotonic

DIRECTIONS = ("down", "left", "right", "up")
WALK_SEQUENCE = (0, 1, 0, 2)
FRAME_MS = 160
ASSET = Path(__file__).resolve().parent / "assets" / "sprites" / "mia-walk.png.b64"

class WalkCycle:
    def __init__(self, choose=None):
        self.choose = choose or random.choice
        self.direction = "down"
        self.phase = 0
        self.active = False

    def start(self):
        if not self.active:
            self.direction = self.choose(DIRECTIONS)
            self.phase = 0
            self.active = True
        return self.current()

    def current(self):
        return (self.direction, WALK_SEQUENCE[self.phase]) if self.active else ("down", 0)

    def advance(self):
        if self.active:
            self.phase = (self.phase + 1) % len(WALK_SEQUENCE)
        return self.current()

    def stop(self):
        self.active = False
        self.phase = 0
        return self.current()

class WalkingSprite:
    """Tk-only renderer; callbacks run on UI thread, not the cognitive worker."""
    def __init__(self, root, label, choose=None):
        import tkinter as tk
        self.root = root
        self.label = label
        self.cycle = WalkCycle(choose)
        self.timer = None
        self.frames = {}
        self.scale = 1
        self.wardrobe=WardrobeCycle()
        self.wardrobe_timer=None
        self.dressing_frame=None
        self.dressing_motion=None
        self.dressing_done=None
        self.dressing_phase=0
        self.available = False
        try:
            png = base64.b64decode(ASSET.read_text(encoding="ascii").strip(), validate=True)
            sheet = tk.PhotoImage(master=root, data=base64.b64encode(png).decode("ascii"), format="png")
            if (sheet.width(), sheet.height()) != (96, 192):
                raise ValueError("Invalid sprite sheet dimensions")
            for row, direction in enumerate(DIRECTIONS):
                for col in range(3):
                    frame = tk.PhotoImage(master=root, width=32, height=48)
                    frame.tk.call(str(frame), "copy", str(sheet), "-from",
                                  col*32, row*48, (col+1)*32, (row+1)*48)
                    self.frames[(direction,col,1)] = frame
                    self.frames[(direction,col,2)] = frame.zoom(2,2)
            for outfit in CLOTHES:
                if outfit=="gym":
                    continue
                for direction in DIRECTIONS:
                    for col in range(3):
                        base=self.frames[(direction,col,1)]
                        frame=base.copy()
                        for y in range(28,46):
                            for x in range(32):
                                if base.transparency_get(x,y):
                                    continue
                                color=dress_pixel(x,y,base.get(x,y),outfit,direction)
                                if color:
                                    frame.put(color,(x,y))
                        self.frames[(outfit,direction,col,1)]=frame
                        self.frames[(outfit,direction,col,2)]=frame.zoom(2,2)
            private=tk.PhotoImage(master=root,width=32,height=48)
            private.put("#31495b",to=(3,5,29,45))
            private.put("#9dc0cb",to=(2,3,30,6))
            for x in (5,11,17,23):
                private.put("#56798a",to=(x,6,x+3,44))
            self.frames[("private",1)]=private
            self.frames[("private",2)]=private.zoom(2,2)
            self.available = True
            self.render()
        except (OSError, ValueError, tk.TclError):
            # Visual assets are optional. A missing sprite never prevents conversation.
            self.frames.clear()

    def render(self):
        if self.available:
            direction, index = self.cycle.current()
            outfit=self.dressing_frame or self.wardrobe.outfit
            if outfit=="private":
                self.label.configure(image=self.frames[("private",self.scale)])
                return
            if self.dressing_frame:
                direction="down"
                index=(0,1,0,2)[self.dressing_phase%4]
            key=(direction,index,self.scale) if outfit=="gym" else (outfit,direction,index,self.scale)
            self.label.configure(image=self.frames[key])

    def resize(self, height):
        scale = 2 if height >= 620 else 1
        if self.scale != scale:
            self.scale = scale
            self.render()

    def start(self):
        if not self.available or self.cycle.active or self.wardrobe.active:
            return
        self.cycle.start()
        self.render()
        self.timer = self.root.after(FRAME_MS,self.tick)

    def tick(self):
        self.timer = None
        if not self.cycle.active:
            return
        self.cycle.advance()
        self.render()
        self.timer = self.root.after(FRAME_MS,self.tick)

    def change_outfit(self,target,progress,done):
        if not self.available:
            progress("Wardrobe artwork unavailable.")
            done()
            return
        if self.wardrobe.active:
            raise RuntimeError("Wardrobe is already changing.")
        self.stop()
        self.dressing_done=done
        self._dress_step(self.wardrobe.begin(target),progress)

    def _dress_step(self,step,progress):
        self.wardrobe_timer=None
        if self.dressing_motion is not None:
            self.root.after_cancel(self.dressing_motion)
            self.dressing_motion=None
        if step is None:
            self.dressing_frame=None
            self.render()
            done,self.dressing_done=self.dressing_done,None
            if done:
                done()
            return
        self.dressing_frame,label,duration=step
        self.dressing_phase=0
        progress(label)
        self.render()
        if self.dressing_frame!="private":
            self.dressing_motion=self.root.after(FRAME_MS,self._dress_motion)
        self.wardrobe_timer=self.root.after(duration,lambda:self._dress_step(self.wardrobe.advance(),progress))

    def _dress_motion(self):
        self.dressing_motion=None
        if self.wardrobe.active and self.dressing_frame!="private":
            self.dressing_phase+=1
            self.render()
            self.dressing_motion=self.root.after(FRAME_MS,self._dress_motion)

    def cancel_wardrobe(self):
        for name in ("wardrobe_timer","dressing_motion"):
            timer=getattr(self,name)
            if timer is not None:
                self.root.after_cancel(timer)
                setattr(self,name,None)
        self.wardrobe.cancel()
        self.dressing_done=None
        self.dressing_frame=None
        self.render()

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.cycle.stop()
        self.render()


class SpeakingPortrait:
    """Four aligned provisional mouth frames; no arbitrary talking loop."""
    def __init__(self,root,label):
        import tkinter as tk
        from mia_lipsync import mouth_frame
        self.root=root
        self.label=label
        self.mouth_frame=mouth_frame
        self.frames={}
        self.available=False
        self.active=False
        self.index=0
        self.scale=1
        self.timer=None
        try:
            asset=ASSET.with_name("mia-portrait.png.b64")
            png=base64.b64decode(asset.read_text(encoding="ascii").strip(),validate=True)
            sheet=tk.PhotoImage(master=root,data=base64.b64encode(png).decode("ascii"),format="png")
            if (sheet.width(),sheet.height())!=(384,96):
                raise ValueError("Invalid portrait sheet dimensions")
            for index in range(4):
                frame=tk.PhotoImage(master=root,width=96,height=96)
                frame.tk.call(str(frame),"copy",str(sheet),"-from",index*96,0,(index+1)*96,96)
                self.frames[(index,1)]=frame
                self.frames[(index,2)]=frame.zoom(2,2)
            self.available=True
        except (OSError,ValueError,tk.TclError):
            self.frames.clear()

    def render(self):
        if self.active:
            self.label.configure(image=self.frames[(self.index,self.scale)])

    def resize(self,width,height):
        self.scale=2 if width>=820 and height>=540 else 1
        self.render()

    def start(self):
        if self.available:
            self.active=True
            self.index=0
            self.label.grid(row=0,column=2,sticky="s",padx=(6,0),pady=(0,8))
            self.render()

    def event(self,event):
        if not self.active:
            return
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        if "wave_visemes" in event:
            self.wave_start = monotonic()
            self.wave_cues = iter(event["wave_visemes"])
            self.next_wave_cue()
            return
        self.index=self.mouth_frame(event["id"])
        self.render()
        # Return to rest during silence or missing event gaps. The next real
        # viseme supersedes this timer rather than starting a fake loop.
        self.timer=self.root.after(max(30,min(30000,event["duration_ms"])),self.rest)

    def next_wave_cue(self):
        self.timer = None
        for position, viseme in self.wave_cues:
            delay = round(position - (monotonic() - self.wave_start) * 1000)
            if delay > 0:
                self.render()
                self.timer = self.root.after(delay, self.apply_wave_cue, viseme)
                return
            self.index = self.mouth_frame(viseme)
        self.render()

    def apply_wave_cue(self, viseme):
        self.index = self.mouth_frame(viseme)
        self.render()
        self.next_wave_cue()

    def rest(self):
        self.timer=None
        self.index=0
        self.render()

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        self.active=False
        self.index=0
        self.label.grid_remove()
