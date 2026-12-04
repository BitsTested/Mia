"""Tk renderers for MIA's shared character and action state."""
import random
import hashlib
import base64
from collections import OrderedDict
from pathlib import Path
from time import monotonic

from mia_character import CLIPS, FRAME_INDEX, COLUMNS, ROWS, WIDTH, HEIGHT, DIRECTIONS, THINKING, GBA_ASSET, GBA_SHA256, GBA_ROWS, frame_source, sheet_path, shipped_outfits
from mia_atlas_cleanup import clean_atlas
from mia_detail_art import (DETAIL_ROOT, DETAIL_SCALE, PACK_ROOT, approved_clips, approved_strips,
                            detail_clip, portrait_divisor, scaling)
from mia_character import GBA_INDEX, automatic_activities
from mia_character import GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256
from mia_character import EXERCISE_ASSET, EXERCISE_SHA256
from mia_character import BATHROOM_ASSET, COVERED_TRANSITIONS
from mia_lipsync import mouth_frame
from mia_wardrobe import WardrobeCycle, frame_deadline_ms

FRAME_MS = 140
ASSET = Path(__file__).resolve().parent / "assets" / "sprites" / "mia-walk.png.b64"


def illustrated_atlas():
    source = GBA_ASSET.read_bytes()
    if (hashlib.sha256(source).hexdigest() != GBA_SHA256
            or int.from_bytes(source[16:20], "big") != WIDTH * COLUMNS
            or int.from_bytes(source[20:24], "big") != HEIGHT * GBA_ROWS):
        return None
    try:
        runtime = GBA_RUNTIME_ASSET.read_bytes()
    except OSError:
        runtime = b""
    if hashlib.sha256(runtime).hexdigest() == GBA_RUNTIME_SHA256:
        return runtime
    cleaned, _ = clean_atlas(source, WIDTH, HEIGHT, GBA_INDEX.values())
    return cleaned


def illustrated_exercises():
    try:
        data = EXERCISE_ASSET.read_bytes()
    except OSError:
        return None
    return data if hashlib.sha256(data).hexdigest() == EXERCISE_SHA256 else None


class WalkCycle:
    def __init__(self, choose=None, activities=DIRECTIONS):
        self.choose = choose or random.choice
        self.activities = activities
        self.direction = "down"
        self.phase = 0
        self.active = False

    def start(self):
        if not self.active:
            selected = self.choose(self.activities)
            self.direction = selected if selected in self.activities else self.activities[0]
            self.phase = 0
            self.active = True
        return self.current()

    def current(self):
        if not self.active:
            return "down", 0
        return self.direction, self.phase

    def advance(self):
        if self.active:
            self.phase = (self.phase + 1) % CLIPS[self.direction]
        return self.current()

    def stop(self):
        self.active = False
        self.phase = 0
        return self.current()


class CharacterArt:
    def __init__(self, root):
        import tkinter

        self.tk = tkinter
        self.root = root
        self.bathroom = None
        self.sheets = OrderedDict()
        self.frames = OrderedDict()
        self.detail_root = DETAIL_ROOT
        self.detail_clips = {}
        self.pack_root = PACK_ROOT
        self.approved_clips = approved_clips(self.pack_root)
        self.approved_sheets = OrderedDict()
        self.invalid_clips = set()
        self.gba_data = None
        try:
            self.gba_data = illustrated_atlas()
        except (OSError, ValueError):
            pass
        self.gba_available = self.gba_data is not None
        self.exercise_data = illustrated_exercises()
        # Read each PNG's IHDR before making an outfit available.
        self.available = []
        for outfit in shipped_outfits():
            try:
                with sheet_path(outfit).open("rb") as source:
                    header = source.read(24)
                if (header[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                        and int.from_bytes(header[16:20], "big") == WIDTH * COLUMNS
                        and int.from_bytes(header[20:24], "big") == HEIGHT * ROWS):
                    self.available.append(outfit)
            except OSError:
                continue

    def sheet(self, outfit):
        if outfit not in self.sheets:
            data = {"gym-gba": self.gba_data, "gym-exercises": self.exercise_data}.get(outfit)
            if data is not None:
                self.sheets[outfit] = self.tk.PhotoImage(master=self.root, data=base64.b64encode(data))
            else:
                self.sheets[outfit] = self.tk.PhotoImage(master=self.root, file=sheet_path(outfit))
            if len(self.sheets) > 2:
                self.sheets.popitem(last=False)
        else:
            self.sheets.move_to_end(outfit)
        return self.sheets[outfit]

    def detail_path(self, outfit, clip, index):
        # Only covered garment actions are eligible for optional detailed art.
        # Bathroom sequences retain the existing dedicated privacy artwork.
        if clip not in ("idle", "talk0", "talk1", "talk2", "talk3", *THINKING, *COVERED_TRANSITIONS):
            return None
        key = outfit, clip
        if key not in self.detail_clips:
            for root in (self.detail_root, GBA_ASSET.parent / "detail"):
                paths = detail_clip(root, outfit, clip, CLIPS[clip], WIDTH, HEIGHT)
                if not paths:
                    continue
                try:
                    for path in paths:
                        self.tk.PhotoImage(master=self.root, file=str(path))
                except (OSError, self.tk.TclError):
                    continue
                break
            else:
                paths = ()
            self.detail_clips[key] = paths
        paths = self.detail_clips[key]
        return paths[index] if paths else None

    def approved_clip(self, outfit, clip):
        key = outfit, clip
        hashes = self.approved_clips.get(key)
        if hashes is None or key in self.invalid_clips:
            return ()
        if key in self.approved_sheets:
            self.approved_sheets.move_to_end(key)
            return self.approved_sheets[key]
        data = approved_strips(self.pack_root, outfit, clip, hashes)
        try:
            pair = tuple(self.tk.PhotoImage(master=self.root, data=base64.b64encode(strip))
                         for strip in data)
        except self.tk.TclError:
            pair = ()
        if not pair:
            self.invalid_clips.add(key)
            return ()
        self.approved_sheets[key] = pair
        if len(self.approved_sheets) > 2:
            self.approved_sheets.popitem(last=False)
        return pair

    def private_shower_frame(self, index, divisor):
        """Compose a private scene from the established character artwork.

        The stall is opaque, and only a cropped head is ever copied. No
        separate body model or unverified anatomy is introduced.
        """
        if self.bathroom is None:
            self.bathroom = self.tk.PhotoImage(master=self.root, file=BATHROOM_ASSET)
        scene = self.tk.PhotoImage(master=self.root, width=WIDTH, height=HEIGHT)
        scene.tk.call(str(scene), "copy", str(self.bathroom))
        if self.gba_available:
            sheet = self.sheet("gym-gba")
            position = GBA_INDEX["idle", 0]
            x, y = position % COLUMNS * WIDTH, position // COLUMNS * HEIGHT
            # Copy only the head region of the canonical illustrated sprite.
            # The screen overlaps the bottom of this crop in every frame.
            bob = (0, 0, 1, 1, 0, 0, -1, -1)[index]
            scene.tk.call(str(scene), "copy", str(sheet),
                          "-from", x+14, y, x+98, y+56,
                          "-to", 19, 5+bob,
                          "-compositingrule", "overlay")
        # Fully opaque enclosure with restrained highlights and moving droplets.
        scene.put("#283842", to=(25, 58, 106, 154))
        scene.put("#54717c", to=(28, 61, 103, 151))
        scene.put("#5d7c85", to=(30, 64, 100, 148))
        scene.put("#a1b4b7", to=(25, 58, 106, 61))
        scene.put("#354c57", to=(65, 61, 68, 151))
        scene.put("#a1b4b7", to=(71, 100, 73, 116))
        for k in range(9):
            x = 33 + (k*13) % 59
            y = 67 + (k*17 + index*5) % 73
            scene.put("#71939e", to=(x, y, x+1, y+5))
        image = self.tk.PhotoImage(master=self.root)
        factor, reduction = scaling(divisor)
        image.tk.call(str(image), "copy", str(scene),
                      "-zoom", factor, factor, "-subsample", reduction, reduction)
        return image

    def frame(self, outfit, clip, index, divisor, bathroom=False, detail=False):
        pair = self.approved_clip(outfit, clip)
        key = outfit, clip, index, divisor, bathroom, detail, bool(pair)
        if key not in self.frames:
            if clip == "private":
                image = self.private_shower_frame(index, divisor)
                self.frames[key] = image
                if len(self.frames) > 110:
                    self.frames.popitem(last=False)
                return image
            image = self.tk.PhotoImage(master=self.root)
            factor, reduction = scaling(divisor)
            path = self.detail_path(outfit, clip, index) if detail and not bathroom and not pair else None
            if path is not None:
                try:
                    native = self.tk.PhotoImage(master=self.root, file=str(path))
                    zoom, sub = scaling(divisor, DETAIL_SCALE)
                    image.tk.call(str(image), "copy", str(native),
                                  "-zoom", zoom, zoom, "-subsample", sub, sub,
                                  "-compositingrule", "overlay")
                except (OSError, self.tk.TclError):
                    self.detail_clips[outfit, clip] = ()
                else:
                    self.frames[key] = image
                    if len(self.frames) > 110:
                        self.frames.popitem(last=False)
                    return image
            if bathroom:
                if self.bathroom is None:
                    self.bathroom = self.tk.PhotoImage(master=self.root, file=BATHROOM_ASSET)
                image.tk.call(str(image), "copy", str(self.bathroom),
                              "-zoom", factor, factor, "-subsample", reduction, reduction)
            if pair:
                native = detail and not bathroom
                logical, detailed = pair
                sheet = detailed if native else logical
                scale = DETAIL_SCALE if native else 1
                width, height = WIDTH * scale, HEIGHT * scale
                x, y = 0, index * height
                factor, reduction = scaling(divisor, scale)
            else:
                source, position = frame_source(outfit, clip, index, self.gba_available,
                                                exercises=self.exercise_data is not None)
                x, y = position % COLUMNS * WIDTH, position // COLUMNS * HEIGHT
                width, height = WIDTH, HEIGHT
                sheet = self.sheet(source)
            image.tk.call(str(image), "copy", str(sheet), "-from", x, y, x + width, y + height,
                          "-zoom", factor, factor, "-subsample", reduction, reduction,
                          "-compositingrule", "overlay")
            self.frames[key] = image
            if len(self.frames) > 110:
                self.frames.popitem(last=False)
        else:
            self.frames.move_to_end(key)
        return self.frames[key]


class WalkingSprite:
    def __init__(self, root, label, choose=None):
        self.root = root
        self.label = label
        self.art = CharacterArt(root)
        self.cycle = WalkCycle(choose, THINKING)
        self.wardrobe = WardrobeCycle(self.art.available)
        self.available = "gym" in self.art.available
        self.timer = None
        self.divisor = 4
        self.stage = None
        self.dressing_frame = None
        self.dressing_phase = 0
        self.detail_dressing = False
        self.stage_started = 0.0
        self.changed = lambda: None
        self.wardrobe_failed = lambda: None
        self.image = None
        if self.available:
            try:
                self.render()
            except self.art.tk.TclError:
                self.available = False

    def state(self):
        if self.stage:
            return self.stage.outfit, self.stage.clip, self.dressing_phase
        if self.wardrobe.awaiting_commit:
            return self.wardrobe.target, "idle", 0
        if self.cycle.active:
            clip, index = self.cycle.current()
            return self.wardrobe.outfit, clip, index
        return self.wardrobe.outfit, "idle", 0

    def render(self):
        if self.available:
            self.image = self.art.frame(*self.state(), self.divisor, self.in_bathroom())
            self.label.configure(image=self.image)
        self.changed()

    def in_bathroom(self):
        return bool(self.stage and self.wardrobe.shower and self.stage.clip in COVERED_TRANSITIONS)

    def resize(self, height):
        divisor = 3 if height >= 560 else 4
        if self.divisor != divisor:
            self.divisor = divisor
            self.render()

    def clear_timer(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def start(self):
        if not self.available or self.cycle.active or self.wardrobe.active:
            return
        self.cycle.activities = automatic_activities(self.wardrobe.outfit, self.art.gba_available)
        self.cycle.start()
        self.render()
        self.timer = self.root.after(FRAME_MS, self.tick)

    def tick(self):
        self.cycle.advance()
        self.render()
        self.timer = self.root.after(FRAME_MS, self.tick)

    def stop(self):
        if self.cycle.active:
            self.clear_timer()
            self.cycle.stop()
            self.render()

    def load_outfit(self, outfit):
        self.cancel_wardrobe()
        self.wardrobe.load(outfit)
        self.render()

    def change_outfit(self, request, progress, done):
        if not self.available or self.wardrobe.active:
            return False
        self.stop()
        stage = self.wardrobe.begin(request)
        if not stage:
            return False
        try:
            # Preflight both outfits; avoid starting a transaction with a broken atlas.
            for outfit in {self.wardrobe.outfit, self.wardrobe.target}:
                self.art.sheet(outfit)
            self.detail_dressing = not self.wardrobe.shower and all(
                self.art.approved_clip(s.outfit, s.clip)
                or self.art.detail_path(s.outfit, s.clip, 0) is not None
                for s in self.wardrobe.stages
            )
        except (OSError, ValueError, KeyError, self.art.tk.TclError):
            self.cancel_wardrobe()
            return False
        self.begin_stage(stage, progress, done)
        return True

    def begin_stage(self, stage, progress, done):
        self.timer = None
        self.stage = stage
        self.dressing_frame = stage.clip if stage else None
        if stage is None:
            # Keep the finished target visible while the worker saves it.
            # The previous outfit remains the committed value until success.
            done(self.wardrobe.target)
            return
        progress(stage.label)
        self.stage_started = monotonic()
        self.animate_stage(0, progress, done)

    def animate_stage(self, index, progress, done):
        self.timer = None
        if self.stage is None:
            return
        self.dressing_phase = index
        try:
            self.render()
        except (OSError, ValueError, KeyError, self.art.tk.TclError):
            try:
                self.cancel_wardrobe()
            except (OSError, ValueError, KeyError, self.art.tk.TclError):
                self.available = False
                self.label.configure(image="")
            self.wardrobe_failed()
            return
        length = CLIPS[self.stage.clip]
        if index + 1 == length:
            callback = lambda: self.begin_stage(self.wardrobe.advance(), progress, done)
        else:
            callback = lambda: self.animate_stage(index + 1, progress, done)
        # Rendering time counts toward the frame interval rather than adding
        # an additional full interval on slow Windows displays. Never skip a frame.
        deadline = self.stage_started + frame_deadline_ms(self.stage, index, length) / 1000
        self.timer = self.root.after(max(32, round((deadline - monotonic()) * 1000)), callback)

    def commit_wardrobe(self, outfit):
        self.wardrobe.commit(outfit)
        self.detail_dressing = False
        self.stage = None
        self.dressing_frame = None
        self.render()

    def cancel_wardrobe(self):
        if self.wardrobe.active:
            self.clear_timer()
            self.wardrobe.cancel()
        self.detail_dressing = False
        self.stage = None
        self.dressing_frame = None
        self.render()


class SpeakingPortrait:
    """Full-body renderer with a shared outfit and audio-driven mouth poses."""
    def __init__(self, root, label, avatar):
        self.root = root
        self.label = label
        self.avatar = avatar
        self.available = avatar.available
        self.active = False
        self.visible = False
        self.index = 0
        self.pose = 0
        self.divisor = 2
        self.timer = None
        self.idle_timer = None
        self.image = None
        self.mouth_frame = mouth_frame

    def render(self):
        if not self.available:
            return
        if not self.visible and not self.active and not self.avatar.stage:
            self.label.grid_remove()
            return
        if not self.label.winfo_manager():
            self.label.grid(row=0, column=2, sticky="s", padx=(6,0), pady=(0,4))
        outfit, clip, index = self.avatar.state()
        if not self.avatar.stage and not self.avatar.cycle.active:
            clip = f"talk{self.index}" if self.active else "idle"
            index = self.pose
        if not self.avatar.available:
            self.label.grid_remove()
            return
        detail = not self.avatar.stage or self.avatar.detail_dressing
        image = self.avatar.art.frame(outfit, clip, index, self.divisor, self.avatar.in_bathroom(), detail=detail)
        if image is not self.image:
            self.image = image
            self.label.configure(image=self.image)

    def resize(self, height, width=0):
        # Reserve chat space and choose a closer fit for the full-body view.
        divisor = portrait_divisor(height, width, HEIGHT, WIDTH)
        if self.divisor != divisor:
            self.divisor = divisor
            self.render()

    def animate_idle(self):
        self.idle_timer = None
        if self.visible or self.active:
            if not self.avatar.stage and not self.avatar.cycle.active:
                self.pose = (self.pose + 1) % 4
                self.render()
            self.idle_timer = self.root.after(420, self.animate_idle)

    def show_idle(self, visible):
        self.visible = visible
        if visible and self.idle_timer is None:
            self.animate_idle()
        elif not visible and self.idle_timer is not None:
            self.root.after_cancel(self.idle_timer)
            self.idle_timer = None
        self.render()

    def start(self):
        if self.available:
            self.active = True
            self.index = 0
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
            self.timer = None
        self.active = False
        self.index = 0
        self.render()

    def cancel_timers(self):
        for timer in (self.timer, self.idle_timer):
            if timer is not None:
                self.root.after_cancel(timer)
        self.timer = self.idle_timer = None
