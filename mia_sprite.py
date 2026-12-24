"""Tk renderers for MIA's shared character and action state."""
import random
import os
import hashlib
from collections import OrderedDict, defaultdict, deque
from math import ceil
from pathlib import Path
from statistics import median
from time import monotonic

from mia_character import (ACTIVITIES, APPROVED_EXERCISES, CLIPS, COLUMNS, ROWS, WIDTH, HEIGHT, DIRECTIONS,
                           GBA_ASSET, GBA_SHA256, frame_source, sheet_path, shipped_outfits)
from mia_atlas_cleanup import clean_atlas
from mia_character import EXERCISE_INDEX, EXERCISE_REVIEW_ASSET, EXERCISE_REVIEW_SHA256, GBA_INDEX, automatic_activities
from mia_character import (GBA_REGISTERED_ASSET, GBA_REGISTERED_INDEX, GBA_REGISTERED_SHA256,
                           GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256, REGISTERED_CLIPS, PLAYBACK_CLIPS)
from mia_character import ARM_INDEX, APPROVED_ARM_CLIPS, approved_arm_data, SQUAT_ANIME_ASSET, SQUAT_ANIME_SHA256, CURL_ANIME_ASSET, CURL_ANIME_SHA256, LATERAL_ANIME_ASSET, LATERAL_ANIME_SHA256, TRICEPS_ANIME_ASSET, TRICEPS_ANIME_SHA256, CYCLING_ANIME_ASSET, CYCLING_ANIME_SHA256
from mia_character import BATHROOM_ASSET, COVERED_TRANSITIONS, enabled_outfits, WARDROBE_TRANSITIONS_ENABLED
from mia_lipsync import mouth_frame
import mia_animation_084 as anim084
import mia_walk_1ef2 as walk_candidate
import mia_walk_1ef7 as reconstructed_walk
from mia_wardrobe import WardrobeCycle

FRAME_MS = 95
ORIGINAL_FRONT_FRAME_MS = 140
EXERCISE_FRAME_MS = 140
SQUAT_ANIME_FRAME_MS = 150
PREVIEW_CYCLES = 6
THINKING_ACTIVITY_DELAY_MS = 120
EXERCISE_LABELS = {"curls":"Biceps curls", "triceps":"Overhead triceps extensions",
                   "lateral_raises":"Shoulder raises", "squats":"Squats", "cycling":"Cycling"}
ASSET = Path(__file__).resolve().parent / "assets" / "sprites" / "mia-walk.png.b64"


def verified_illustration(path, expected_sha):
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return data if hashlib.sha256(data).hexdigest() == expected_sha else None


class ExerciseRotation:
    """Shuffle the verified exercise set, without repeats across a full round."""
    def __init__(self, shuffle=None):
        self.shuffle = shuffle or random.shuffle
        self.available = ()
        self.remaining = []
        self.last = None

    def next(self, activities):
        approved = tuple(clip for clip in (*APPROVED_ARM_CLIPS, *APPROVED_EXERCISES)
                         if clip in activities)
        if approved != self.available:
            self.available = approved
            self.remaining = []
        if not approved:
            return None
        if not self.remaining:
            self.remaining = list(approved)
            self.shuffle(self.remaining)
            if len(self.remaining) > 1 and self.remaining[-1] == self.last:
                self.remaining[-1], self.remaining[0] = self.remaining[0], self.remaining[-1]
        self.last = self.remaining.pop()
        return self.last


class WalkCycle:
    def __init__(self, choose=None, activities=DIRECTIONS, *, registered=False):
        self.choose = choose or random.choice
        self.activities = activities
        self.direction = "down"
        self.phase = 0
        self.active = False
        self.lengths = PLAYBACK_CLIPS if registered else CLIPS
        self.next_contact = dict.fromkeys(DIRECTIONS, 0) if registered else {}

    def start(self, selected=None):
        if not self.active:
            selected = self.choose(self.activities) if selected is None else selected
            self.direction = selected if selected in self.activities else self.activities[0]
            self.phase = self.next_contact.get(self.direction, 0)
            if self.direction in self.next_contact:
                # A quick reply can interrupt the first step. Start the next
                # turn in this direction on the other leg without delaying it.
                self.next_contact[self.direction] = self.lengths[self.direction] // 2 - self.phase
            self.active = True
        return self.current()

    def current(self):
        if not self.active:
            return "down", 0
        return self.direction, self.phase

    def advance(self):
        if self.active:
            self.phase = (self.phase + 1) % self.lengths[self.direction]
        return self.current()

    def stop(self):
        self.active = False
        self.phase = 0
        return self.current()


class CharacterArt:
    def __init__(self, root, *, review_exercises=False):
        import tkinter

        self.tk = tkinter
        self.root = root
        self.bathroom = None
        self.sheets = OrderedDict()
        self.frames = OrderedDict()
        self.last_cell = None
        self.gba_data = verified_illustration(GBA_REGISTERED_ASSET, GBA_REGISTERED_SHA256)
        self.gba_runtime_available = self.gba_data is not None
        self.reconciled_084_data = (anim084.load_verified() if self.gba_runtime_available and not review_exercises else None)
        self.walk_1ef2_data = walk_candidate.load_verified(self.reconciled_084_data)
        self.walk_1ef7_data = None
        self.walk_1ef7_clips = {}
        self.original_front_data = verified_illustration(GBA_ASSET, GBA_SHA256)
        self.review_exercises = review_exercises
        self.exercise_data = verified_illustration(EXERCISE_REVIEW_ASSET, EXERCISE_REVIEW_SHA256)
        self.cycling_anime_data = (verified_illustration(CYCLING_ANIME_ASSET, CYCLING_ANIME_SHA256)
                                   if self.exercise_data is not None and not review_exercises
                                   and os.environ.get("MIA_USE_LEGACY_CYCLING") != "1" else None)
        self.squat_anime_data = (verified_illustration(SQUAT_ANIME_ASSET, SQUAT_ANIME_SHA256)
                                if self.exercise_data is not None and not review_exercises
                                and os.environ.get("MIA_USE_LEGACY_SQUATS") != "1" else None)
        if self.gba_data is None:
            self.gba_data = verified_illustration(GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256)
        if self.gba_data is None:
            source = verified_illustration(GBA_ASSET, GBA_SHA256)
            if source is not None:
                try:
                    self.gba_data, self.gba_removed = clean_atlas(source, WIDTH, HEIGHT, GBA_INDEX.values())
                except ValueError:
                    pass
        self.gba_available = self.gba_data is not None
        self.arm_data = approved_arm_data()
        self.arm_available = self.arm_data is not None
        self.lateral_anime_data = (verified_illustration(LATERAL_ANIME_ASSET, LATERAL_ANIME_SHA256)
                                  if self.arm_available and not review_exercises
                                  and os.environ.get("MIA_USE_LEGACY_LATERAL") != "1" else None)
        self.triceps_anime_data = (verified_illustration(TRICEPS_ANIME_ASSET, TRICEPS_ANIME_SHA256)
                                  if self.arm_available and not review_exercises
                                  and os.environ.get("MIA_USE_LEGACY_TRICEPS") != "1" else None)
        self.curl_anime_data = (verified_illustration(CURL_ANIME_ASSET, CURL_ANIME_SHA256)
                               if self.arm_available and not review_exercises
                               and os.environ.get("MIA_USE_LEGACY_CURLS") != "1" else None)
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
            data = {"gym-gba": self.gba_data, "gym-exercises": self.exercise_data,
                    "gym-arm-approved": self.arm_data,
                    anim084.SOURCE: self.reconciled_084_data,
                    walk_candidate.SOURCE: getattr(self,"walk_1ef2_data",None),
                    reconstructed_walk.SOURCE: getattr(self,"walk_1ef7_data",None),
                    "gym-squats-anime": self.squat_anime_data,
                    "gym-cycling-anime": self.cycling_anime_data,
                    "gym-curls-anime": self.curl_anime_data,
                    "gym-lateral-anime": self.lateral_anime_data,
                    "gym-triceps-anime": self.triceps_anime_data,
                    "gym-original-front": self.original_front_data}.get(outfit)
            if data is not None:
                self.sheets[outfit] = self.tk.PhotoImage(master=self.root, data=data, format="png")
            else:
                self.sheets[outfit] = self.tk.PhotoImage(master=self.root, file=sheet_path(outfit))
            if len(self.sheets) > 2:
                self.sheets.popitem(last=False)
        else:
            self.sheets.move_to_end(outfit)
        return self.sheets[outfit]

    def activities(self, outfit):
        activities = automatic_activities(outfit, self.gba_runtime_available, self.arm_available,
                                          verified_exercises=self.exercise_data is not None)
        if outfit == "gym" and self.original_front_data is None:
            return tuple(clip for clip in activities if clip != "down") or ("idle",)
        return activities

    def source_for_frame(self, outfit, clip, index):
        if outfit == "gym" and clip in getattr(self,"walk_1ef7_clips",{}):
            frames = self.walk_1ef7_clips[clip]["frames"]
            kind, phase = frames[index % len(frames)]
            if kind == "addition":
                return reconstructed_walk.SOURCE, phase
            return anim084.SOURCE, anim084.position(clip,phase)
        if outfit == "gym" and getattr(self,"walk_1ef2_data",None) is not None:
            position=walk_candidate.position(clip,index)
            if position is not None:
                return walk_candidate.SOURCE,position
        if outfit == "gym" and getattr(self, "reconciled_084_data", None) is not None:
            position = anim084.position(clip, index)
            if position is not None:
                return anim084.SOURCE, position
        key = clip, index
        if outfit == "gym":
            if clip == "down" and self.gba_runtime_available:
                if self.original_front_data is not None and key in GBA_INDEX:
                    return "gym-original-front", GBA_INDEX[key]
                return "gym-gba", GBA_REGISTERED_INDEX["idle", 0]
            if clip == "curls" and self.curl_anime_data is not None and key in ARM_INDEX:
                return "gym-curls-anime", index
            if clip == "lateral_raises" and self.lateral_anime_data is not None and key in ARM_INDEX:
                return "gym-lateral-anime", index
            if clip == "triceps" and self.triceps_anime_data is not None and key in ARM_INDEX:
                return "gym-triceps-anime", index
            if self.arm_available and key in ARM_INDEX and not self.review_exercises:
                return "gym-arm-approved", ARM_INDEX[key]
            if clip == "cycling" and self.cycling_anime_data is not None and key in EXERCISE_INDEX:
                return "gym-cycling-anime", index
            if clip == "squats" and self.squat_anime_data is not None and key in EXERCISE_INDEX:
                return "gym-squats-anime", index
            if self.exercise_data is not None and key in EXERCISE_INDEX and (
                    self.review_exercises or clip in APPROVED_EXERCISES):
                return "gym-exercises", EXERCISE_INDEX[key]
            if clip in ACTIVITIES and not self.review_exercises:
                clip, index = "idle", 0
            if self.gba_runtime_available and (clip, index) in GBA_REGISTERED_INDEX:
                return "gym-gba", GBA_REGISTERED_INDEX[clip, index]
        # If the registered sheet is unavailable, use the first illustrated
        # standing pose and its matching visemes instead of shifting gestures.
        if outfit == "gym" and not self.gba_runtime_available and (clip == "idle" or clip.startswith("talk")):
            index = 0
        return frame_source(outfit, clip, index, self.gba_available)

    def frame(self, outfit, clip, index, divisor, bathroom=False):
        key = outfit, clip, index, divisor, bathroom
        if key not in self.frames:
            source, position = self.source_for_frame(outfit, clip, index)
            x = position % COLUMNS * WIDTH
            y = position // COLUMNS * HEIGHT
            sheet = self.sheet(source)
            image = self.tk.PhotoImage(master=self.root)
            factor = max(1, -divisor)
            reduction = max(1, divisor)
            if bathroom:
                if self.bathroom is None:
                    self.bathroom = self.tk.PhotoImage(master=self.root, file=BATHROOM_ASSET)
                image.tk.call(str(image), "copy", str(self.bathroom),
                              "-zoom", factor, factor, "-subsample", reduction, reduction)
            if outfit == "gym" and (source in (anim084.SOURCE,walk_candidate.SOURCE,reconstructed_walk.SOURCE) or (clip in DIRECTIONS and source in ("gym-gba", "gym-original-front"))):
                # Both visible views use the same isolated artwork at
                # different scales. Reuse the crop until the next cell.
                if self.last_cell is None or self.last_cell[:2] != (source, position):
                    cell = self.tk.PhotoImage(master=self.root, width=WIDTH, height=HEIGHT)
                    cell.tk.call(str(cell), "copy", str(sheet), "-from", x, y, x + WIDTH, y + HEIGHT,
                                 "-compositingrule", "set")
                    self.last_cell = (source, position, cell)
                cell = self.last_cell[2]
                image.tk.call(str(image), "copy", str(cell), "-zoom", factor, factor,
                              "-subsample", reduction, reduction, "-compositingrule", "overlay")
            else:
                image.tk.call(str(image), "copy", str(sheet), "-from", x, y, x + WIDTH, y + HEIGHT,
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
        upgraded = self.art.gba_runtime_available
        self.cycle = WalkCycle(choose, self.art.activities("gym"), registered=upgraded)
        if self.art.reconciled_084_data is not None:
            self.cycle.lengths = dict(self.cycle.lengths, **anim084.MOTION_LENGTHS)
        if self.art.walk_1ef2_data is not None:
            self.cycle.lengths=dict(self.cycle.lengths,**walk_candidate.MOTION_LENGTHS)
        approved = reconstructed_walk.load_verified(self.art.reconciled_084_data)
        if approved is not None:
            self.art.walk_1ef7_data, self.art.walk_1ef7_clips = approved
            self.cycle.lengths = {**self.cycle.lengths,
                                  **{d: len(clip["frames"]) for d, clip in self.art.walk_1ef7_clips.items()}}
        self.wardrobe = WardrobeCycle(tuple(o for o in self.art.available if o in enabled_outfits()))
        self.available = self.art.gba_available
        self.timer = None
        self.delayed_start = None
        self._walk_deadline = None
        self._last_walk_frame = None
        self.timing_phase = "idle"
        self.frame_timings = defaultdict(lambda: deque(maxlen=256))
        self.ui_timings = defaultdict(lambda: deque(maxlen=256))
        self._last_ui_poll = None
        self.divisor = 4
        self.stage = None
        self.dressing_frame = None
        self.dressing_phase = 0
        self.stage_started = 0.0
        self.changed = lambda: None
        self.wardrobe_failed = lambda: None
        self.image = None
        self.activity_ticks = 0
        self.last_completed_activity = None
        self.exercise_rotation = ExerciseRotation()
        self.preview_limit = None
        self.preview_done = None
        if self.available:
            try:
                self.render()
            except self.art.tk.TclError:
                self.available = False
        # Decode the one verified sheet shared by all four directions before
        # accepting input. The existing two-sheet LRU still bounds residency.
        if self.available and approved is not None:
            try:
                self.art.sheet(reconstructed_walk.SOURCE)
            except self.art.tk.TclError:
                # Leave the idle display intact and allow the usual lazy retry.
                pass

    def state(self):
        if self.stage:
            return self.stage.outfit, self.stage.clip, self.dressing_phase
        if self.cycle.active:
            clip, index = self.cycle.current()
            return self.wardrobe.outfit, clip, index
        return self.wardrobe.outfit, "idle", 0

    def render(self):
        if self.available:
            image = self.art.frame(*self.state(), self.divisor, self.in_bathroom())
            if image is not self.image:
                self.image = image
                self.label.configure(image=image)
        self.changed()

    def set_reconstructed_walk(self, enabled):
        if self.cycle.active or self.stage or self.wardrobe.active:
            return False
        if enabled:
            loaded = reconstructed_walk.load_verified(self.art.reconciled_084_data)
            if loaded is None:
                return False
            self.art.walk_1ef7_data,self.art.walk_1ef7_clips = loaded
            lengths = {d:len(clip["frames"]) for d,clip in self.art.walk_1ef7_clips.items()}
        else:
            self.art.walk_1ef7_data = None
            self.art.walk_1ef7_clips = {}
            modes = walk_candidate.MOTION_LENGTHS if self.art.walk_1ef2_data is not None else anim084.MOTION_LENGTHS
            lengths = {d:modes[d] for d in DIRECTIONS}
        self.art.frames.clear()
        self.art.last_cell = None
        self.cycle.lengths = {**self.cycle.lengths, **lengths}
        self.cycle.next_contact.update(dict.fromkeys(DIRECTIONS,0))
        self.render()
        return True

    def in_bathroom(self):
        return bool(self.stage and self.wardrobe.shower and self.stage.clip in COVERED_TRANSITIONS)

    def resize(self, height):
        divisor = 3 if height >= 560 else 4
        if self.divisor != divisor:
            self.divisor = divisor
            self.render()

    def clear_timer(self):
        self._walk_deadline = None
        self._last_walk_frame = None
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    @property
    def preview_active(self):
        return self.preview_limit is not None and self.cycle.active

    def available_exercises(self):
        if not self.available or self.wardrobe.active or self.stage:
            return ()
        activities = self.art.activities(self.wardrobe.outfit)
        return tuple(clip for clip in EXERCISE_LABELS if clip in activities)

    def start_exercise_preview(self, on_done=None):
        if self.cycle.active and not self.preview_active:
            return None
        clip = self.exercise_rotation.next(self.available_exercises())
        if clip is None:
            return None
        if self.preview_active:
            self.stop()
        if not self.start(clip, preview_cycles=PREVIEW_CYCLES, on_done=on_done):
            return None
        return clip

    def start(self, selected=None, *, preview_cycles=None, on_done=None):
        if not self.available or self.cycle.active or self.wardrobe.active or self.stage:
            return False
        self.cycle.activities = self.art.activities(self.wardrobe.outfit)
        if selected is not None and selected not in self.cycle.activities:
            return False
        if preview_cycles is not None and (selected not in self.available_exercises()
                or type(preview_cycles) is not int or preview_cycles < 1):
            return False
        self.cycle.start(selected)
        self.activity_ticks = 0
        self.preview_limit = (preview_cycles * self.cycle.lengths[selected]
                              if preview_cycles is not None else None)
        self.preview_done = on_done if self.preview_limit is not None else None
        self.render()
        self.schedule_frame()
        return True

    def schedule_thinking_activity(self):
        if self.delayed_start is None and not self.cycle.active:
            def begin():
                self.delayed_start = None
                self.start()
            self.delayed_start = self.root.after(THINKING_ACTIVITY_DELAY_MS, begin)

    def note_ui_poll(self):
        now = monotonic()
        phase = self.timing_phase
        if self._last_ui_poll is not None:
            previous, arrived = self._last_ui_poll
            if previous == phase:
                self.ui_timings[phase].append((now - arrived) * 1000)
        self._last_ui_poll = phase, now

    def timing_summary(self):
        def distribution(values):
            ordered = sorted(values)
            return {"count": len(ordered), "median": round(median(ordered), 3),
                    "p95": round(ordered[ceil(.95 * len(ordered)) - 1], 3), "max": round(ordered[-1], 3)}
        return {
            "walking_style": "approved" if self.art.walk_1ef7_clips else "legacy",
            "ui_poll_interval_ms": {phase: distribution(values) for phase, values in self.ui_timings.items()},
            "walking_intervals": [
                {"phase": phase, "direction": direction, "style": style,
                 "actual_ms": distribution([elapsed for elapsed, _ in values]),
                 "expected_ms": distribution([expected for _, expected in values]),
                 "late_by_20_ms": sum(elapsed > expected + 20 for elapsed, expected in values)}
                for (phase, direction, style), values in self.frame_timings.items()
            ],
        }

    def schedule_frame(self):
        interval = (150 if self.cycle.direction == "cycling" and getattr(getattr(self,"art",None),"cycling_anime_data",None) is not None else
                    150 if self.cycle.direction == "lateral_raises" and getattr(getattr(self,"art",None),"lateral_anime_data",None) is not None else
                    150 if self.cycle.direction == "triceps" and getattr(getattr(self,"art",None),"triceps_anime_data",None) is not None else
                    150 if self.cycle.direction == "curls" and getattr(getattr(self,"art",None),"curl_anime_data",None) is not None else
                    SQUAT_ANIME_FRAME_MS if self.cycle.direction == "squats" and getattr(getattr(self,"art",None),"squat_anime_data",None) is not None else
                    ORIGINAL_FRONT_FRAME_MS if self.cycle.direction == "down" else
                    EXERCISE_FRAME_MS if self.cycle.direction in APPROVED_EXERCISES else FRAME_MS)
        if getattr(getattr(self, "art", None), "reconciled_084_data", None) is not None:
            interval = anim084.FRAME_MS.get(self.cycle.direction, interval)
        if getattr(getattr(self,"art",None),"walk_1ef2_data",None) is not None:
            interval=walk_candidate.FRAME_MS.get(self.cycle.direction,interval)
        clip=getattr(getattr(self,"art",None),"walk_1ef7_clips",{}).get(self.cycle.direction)
        if clip is not None:
            interval=clip["ms"][self.cycle.phase]
            now=monotonic()
            previous=getattr(self,"_walk_deadline",None)
            # Keep normal draw time from accumulating in the loop. After a
            # stall, resume from the current pose without a burst of updates.
            period = interval / 1000
            late = 0 if previous is None else max(0, now - previous)
            # A late paint must not make the next pose flash by. Recover a
            # small drift gradually and re-anchor on a stall or resume.
            catch_up = min(late, period * .08) if late <= period / 3 else 0
            self._walk_deadline = now + period - catch_up
        if self.cycle.direction in DIRECTIONS and hasattr(self, "frame_timings"):
            self._last_walk_frame = monotonic(), interval, self.timing_phase, self.cycle.direction, bool(clip)
        delay = max(1, ceil((self._walk_deadline - now) * 1000)) if clip is not None else interval
        self.timer = self.root.after(delay, self.tick)

    def tick(self):
        self.timer = None
        if not self.cycle.active:
            return
        self.cycle.advance()
        self.render()
        if getattr(self, "_last_walk_frame", None) is not None:
            previous, expected, phase, direction, approved = self._last_walk_frame
            if phase == self.timing_phase:
                style = "approved" if approved else "legacy"
                self.frame_timings[phase, direction, style].append(((monotonic() - previous) * 1000, expected))
        self.activity_ticks += 1
        if self.preview_limit is not None and self.activity_ticks >= self.preview_limit:
            done = self.preview_done
            self.stop()
            if done is not None:
                done()
            return
        self.schedule_frame()

    def stop(self):
        if getattr(self, "delayed_start", None) is not None:
            self.root.after_cancel(self.delayed_start)
            self.delayed_start = None
        self.preview_limit = None
        self.preview_done = None
        if self.cycle.active:
            self.clear_timer()
            outfit, clip, index = self.state()
            source, _ = self.art.source_for_frame(outfit, clip, index)
            if clip in getattr(self.art, "walk_1ef7_clips", {}):
                source = reconstructed_walk.SOURCE
            from mia_avatar_context import completed_activity
            completed = completed_activity({
                "clip": clip, "outfit": outfit, "artwork": source,
                "cycles": self.activity_ticks // self.cycle.lengths[clip],
            })
            if completed is not None and self.available:
                self.last_completed_activity = completed
            self.cycle.stop()
            self.render()

    def load_outfit(self, outfit):
        self.cancel_wardrobe()
        self.wardrobe.load(outfit)
        self.render()

    def change_outfit(self, request, progress, done):
        if not WARDROBE_TRANSITIONS_ENABLED or not self.available or self.wardrobe.active:
            return False
        self.stop()
        stage = self.wardrobe.begin(request)
        if not stage:
            return False
        try:
            self.art.sheet(self.wardrobe.target)
        except self.art.tk.TclError:
            self.cancel_wardrobe()
            return False
        self.begin_stage(stage, progress, done)
        return True

    def begin_stage(self, stage, progress, done):
        self.timer = None
        self.stage = stage
        self.dressing_frame = stage.clip if stage else None
        if stage is None:
            # Keep the previous outfit active until the worker commits the final one.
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
        deadline = self.stage_started + self.stage.duration * (index + 1) / length / 1000
        self.timer = self.root.after(max(32, round((deadline - monotonic()) * 1000)), callback)

    def commit_wardrobe(self, outfit):
        self.wardrobe.commit(outfit)
        self.stage = None
        self.dressing_frame = None
        self.render()

    def cancel_wardrobe(self):
        if self.wardrobe.active:
            self.clear_timer()
            self.wardrobe.cancel()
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
        self.idle_pose = 0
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
            if outfit == "gym" and self.avatar.art.reconciled_084_data is not None:
                index = self.pose if self.active else self.idle_pose
            else:
                index = self.pose % 4
        if not self.avatar.available:
            self.label.grid_remove()
            return
        image = self.avatar.art.frame(outfit, clip, index, self.divisor, self.avatar.in_bathroom())
        if image is not self.image:
            self.image = image
            self.label.configure(image=self.image)

    def resize(self, height, width=0):
        # Integer enlargement keeps crisp pixels and fits the entire figure.
        divisor = -2 if height >= HEIGHT * 2 + 12 and width >= 760 else 1 if height >= HEIGHT + 8 else 2 if height >= HEIGHT // 2 + 8 else 3
        if self.divisor != divisor:
            self.divisor = divisor
            self.render()

    def animate_idle(self):
        self.idle_timer = None
        if self.visible or self.active:
            outfit = self.avatar.state()[0]
            new_art = outfit == "gym" and self.avatar.art.reconciled_084_data is not None
            interval = anim084.FRAME_MS["idle"] if new_art and not self.active else 420
            if not self.avatar.stage and not self.avatar.cycle.active:
                if new_art and not self.active:
                    self.idle_pose = (self.idle_pose + 1) % anim084.CLIP_LENGTHS["idle"]
                else:
                    self.pose = (self.pose + 1) % 4
                self.render()
            self.idle_timer = self.root.after(interval, self.animate_idle)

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
