"""Lightweight four-direction avatar: one random direction per processing turn."""
import base64
import random
from pathlib import Path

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
            self.available = True
            self.render()
        except (OSError, ValueError, tk.TclError):
            # Visual assets are optional. A missing sprite never prevents conversation.
            self.frames.clear()

    def render(self):
        if self.available:
            direction, index = self.cycle.current()
            self.label.configure(image=self.frames[(direction,index,self.scale)])

    def resize(self, height):
        scale = 2 if height >= 620 else 1
        if self.scale != scale:
            self.scale = scale
            self.render()

    def start(self):
        if not self.available or self.cycle.active:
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

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.cycle.stop()
        self.render()
