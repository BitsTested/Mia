"""Desktop wardrobe: covered intermediate outfits and a private shower scene.
No nudity. Pure plans are deterministic and only executed for explicit commands.
"""
import re
import unicodedata

OUTFITS=("gym","business","casual")
CLOTHES=("gym","base","shirt","business","casual")
COMMANDS={
 "change into business attire":"business","change into business clothes":"business",
 "put on your business attire":"business","put on your business clothes":"business",
 "change into a suit":"business","wear business attire":"business",
 "change into gym attire":"gym","change into gym clothes":"gym",
 "put on your gym clothes":"gym","wear gym clothes":"gym",
 "change into casual clothes":"casual","put on casual clothes":"casual",
 "take a shower":"shower","go take a shower":"shower","go shower":"shower",
 "cambiate a ropa de trabajo":"business","ponte ropa de trabajo":"business",
 "ponte ropa de gimnasio":"gym","cambiate a ropa de gimnasio":"gym",
 "ponte ropa casual":"casual","date una ducha":"shower","ve a ducharte":"shower",
}

def command(text):
    text="".join(c for c in unicodedata.normalize("NFKD",text.casefold()) if not unicodedata.combining(c))
    text=re.sub(r"^mia(?:\s*[,!:]\s*|\s+)","",text.strip())
    text=re.sub(r"^please\s+","",text)
    text=text.strip(" .!?¿¡")
    return COMMANDS.get(text)

def plan(current,target):
    if current not in OUTFITS or target not in (*OUTFITS,"shower"):
        raise ValueError("Invalid wardrobe action.")
    if target=="shower":
        return (("base","Getting ready for a shower",800),
                ("private","Showering in private",3000),
                ("base","Getting dressed",700),
                ("shirt","Putting on a fresh shirt",800),
                ("casual","Fresh casual clothes",700))
    if target==current:
        return ((target,"Already dressed",350),)
    return (("base","Changing outer clothes",800),
            ("shirt","Putting on a shirt",800),
            (target,"Finishing outfit",800))

def rgb(color):
    if isinstance(color,str):
        return tuple(int(v) for v in color.split())
    return tuple(color)

def dress_pixel(x,y,color,outfit,direction):
    """Small, palette-based garment art. Keeps face, hair, hands, and silhouette.
    This is a staged costume prototype, not skeletal dressing animation.
    """
    color=rgb(color)
    if outfit=="gym" or y<28:
        return None
    dark=color in ((43,32,31),(10,5,3))
    if 28<=y<=35 and dark and 9<=x<=23:
        if outfit=="base":
            return "#278b8c" if color==(43,32,31) else "#173d45"
        if outfit=="shirt":
            return "#e1dbe2" if color==(43,32,31) else "#8b8e9c"
        if outfit=="business":
            if direction=="down" and abs(x-16)<=1 and y<=31:
                return "#e9e5de"
            return "#334a68" if color==(43,32,31) else "#18283e"
        if outfit=="casual":
            return "#9c6389" if color==(43,32,31) else "#57374d"
    if 36<=y<=41 and dark:
        if outfit in ("base","shirt","casual"):
            return "#405b70" if color==(43,32,31) else "#293e51"
        if outfit=="business":
            return "#2c354a" if color==(43,32,31) else "#151d2b"
    if outfit=="business" and y>=42 and max(color)-min(color)<45 and min(color)>60:
        return "#34343e" if min(color)>140 else "#171820"
    return None

class WardrobeCycle:
    def __init__(self):
        self.outfit="gym"
        self.steps=()
        self.index=0

    @property
    def active(self):
        return bool(self.steps)

    def begin(self,target):
        if self.active:
            return None
        self.steps=plan(self.outfit,target)
        self.index=0
        return self.steps[0]

    def advance(self):
        if not self.active:
            return None
        self.index+=1
        if self.index<len(self.steps):
            return self.steps[self.index]
        self.outfit=self.steps[-1][0]
        self.steps=()
        self.index=0
        return None

    def cancel(self):
        self.steps=()
        self.index=0
