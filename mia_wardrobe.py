"""Explicit bilingual wardrobe intents and a transactional animation sequence."""
import random
import re
import unicodedata
from dataclasses import dataclass

from mia_character import OUTFITS, shipped_outfits

COMMANDS = {
    "gym": ("change into gym attire", "change into gym clothes", "put on your gym clothes", "wear gym clothes", "ponte ropa de gimnasio", "cambiate a ropa de gimnasio"),
    "business": ("change into business attire", "change into business clothes", "put on your business attire", "put on your business clothes", "change into a suit", "wear business attire", "cambiate a ropa de trabajo", "ponte ropa de trabajo"),
    "casual": ("change into casual clothes", "put on casual clothes", "ponte ropa casual", "cambiate a ropa casual"),
    "sleep": ("change into sleepwear", "put on pajamas", "ponte el pijama", "ponte ropa de dormir"),
    "layers": ("change into base layers", "put on a base layer", "ponte ropa interior deportiva"),
    "shower": ("take a shower", "go take a shower", "go shower", "date una ducha", "ve a ducharte", "duchate"),
    "shuffle": ("shuffle your wardrobe", "pick a random outfit", "elige un atuendo al azar", "cambia de ropa al azar"),
}


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def command(text):
    text = re.sub(r"^mia(?:\s*[,!:]\s*|\s+)", "", normalized(text).strip(" .!?¿¡"))
    text = re.sub(r"^(?:please|por favor)(?:,\s*|\s+)", "", text).strip(" .!?¿¡")
    for action, phrases in COMMANDS.items():
        if text in phrases:
            return action
    for outfit, (_, english, spanish) in OUTFITS.items():
        if text in ("wear " + normalized(english), "put on " + normalized(english), "ponte " + normalized(spanish)):
            return "outfit:" + outfit
    return None


def select_outfit(current, request, available, choose=random.choice):
    if request.startswith("outfit:"):
        target = request.partition(":")[2]
        return target if target in available else None
    category = "casual" if request == "shower" else request
    options = tuple(o for o in available if category == "shuffle" or OUTFITS[o][0] == category)
    if not options:
        return None
    return choose(tuple(o for o in options if o != current) or options)


@dataclass(frozen=True)
class Stage:
    clip: str
    outfit: str
    duration: int
    label: str


# Hold the reaching, garment placement and settled poses longer than the
# intermediate movement. Weights change timing, not the authored frame order.
GESTURE_WEIGHTS = {
    "remove_outer": (2, 1, 1, 2, 1, 3),
    "remove_lower": (2, 1, 2, 1, 1, 3),
    "put_on_lower": (2, 1, 2, 1, 1, 3),
    "shirt": (2, 1, 1, 2, 1, 3),
    "adjust": (2, 1, 1, 1, 2, 3),
    "dry": (2, 1, 1, 2, 1, 2),
}

def frame_deadline_ms(stage, index, count):
    """Absolute end time of a frame, relative to the start of its stage."""
    if count <= 0 or not 0 <= index < count:
        raise ValueError("Invalid wardrobe frame.")
    weights = GESTURE_WEIGHTS.get(stage.clip, ())
    if len(weights) != count:
        weights = (1,) * count
    return round(stage.duration * sum(weights[:index + 1]) / sum(weights))

def plan(current, target, shower=False):
    if current not in OUTFITS or target not in OUTFITS:
        raise ValueError("Invalid wardrobe outfit.")
    if current == target and not shower:
        return (Stage("idle", target, 350, "Already dressed"),)
    remove = (Stage("remove_outer", current, 1000, "Removing outer garment"),
              Stage("remove_lower", current, 1050, "Changing into covered attire"))
    dress = (Stage("put_on_lower", target, 1150, "Putting on fresh clothes"),
             Stage("shirt", target, 1100, "Putting on top layer"),
             Stage("adjust", target, 900, "Adjusting clothes"))
    if not shower:
        return remove + dress
    return ((Stage("enter", current, 650, "Entering the bathroom"),) + remove
            + (Stage("shower_controls", current, 680, "Turning on the shower"),
               Stage("private", current, 2350, "Showering in private"),
               Stage("dry", target, 1100, "Drying with a towel")) + dress
            + (Stage("exit", target, 650, "Leaving the bathroom"),))


class WardrobeCycle:
    def __init__(self, available=None, choose=random.choice):
        self.available = shipped_outfits() if available is None else tuple(available)
        self.choose = choose
        self.outfit = "gym"
        self.stages = ()
        self.index = 0
        self.target = None
        self.shower = False

    @property
    def active(self):
        return self.target is not None

    @property
    def awaiting_commit(self):
        return self.active and self.index == len(self.stages)

    def load(self, outfit):
        self.cancel()
        self.outfit = outfit if outfit in self.available else "gym"

    def begin(self, request):
        if self.active:
            return None
        target = select_outfit(self.outfit, request, self.available, self.choose)
        if target is None:
            return None
        self.target = target
        self.shower = request == "shower"
        self.stages = plan(self.outfit, target, self.shower)
        return self.stages[0]

    def advance(self):
        if not self.active or self.awaiting_commit:
            return None
        self.index += 1
        return self.stages[self.index] if self.index < len(self.stages) else None

    def commit(self, outfit):
        if outfit != self.target or self.index != len(self.stages):
            raise ValueError("Wardrobe sequence has not completed.")
        self.outfit = outfit
        self.cancel()

    def cancel(self):
        self.stages = ()
        self.index = 0
        self.target = None
        self.shower = False
