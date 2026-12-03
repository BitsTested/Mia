"""Rasterize the authored MIA poses into source assets (Pillow is build-only)."""
import base64
import io
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import ART, BATHROOM_ASSET, COLUMNS, FRAME_INDEX, FRAMES, HEIGHT, OUTFITS, ROWS, WIDTH

INK = "#211925"
SKIN = "#df9964"
SKIN_SHADE = "#ae634b"
SKIN_LIGHT = "#fac18a"
HAIR = "#281e26"
HAIR_LIGHT = "#563631"
RIM = "#594c68"
STEEL = "#b4adc8"
BASE = ("#587789", "#304554", "#90afb4", "base")
TOWEL = ("#d0c4b8", "#8b8294", "#f2e3d5", "robe")
TOPS = {
    "gym": ("#33303b", "#211d29", "#a181c6", "tank"),
    "gym-jacket": ("#775393", "#402f60", "#c6abd8", "jacket"),
    "gym-teal": ("#468686", "#2d525d", "#9dd2bf", "tee"),
    "business": ("#585669", "#343240", "#ddd0d4", "suit"),
    "business-navy": ("#3d5375", "#263049", "#ece0ce", "blazer"),
    "business-skirt": ("#c4a7b0", "#856678", "#efe0df", "blouse"),
    "casual": ("#a86875", "#774556", "#eda9ac", "tee"),
    "casual-hoodie": ("#678183", "#45545e", "#aabbad", "hoodie"),
    "casual-dress": ("#b17457", "#764655", "#e6ad79", "dress"),
    "sleep": ("#9a82b9", "#5b496d", "#d2badd", "pajamas"),
    "sleep-robe": ("#ac717e", "#6b4b6f", "#dfabaa", "robe"),
    "sleep-set": ("#527687", "#354c64", "#b2c7c6", "night"),
    "layer-bike": ("#486472", "#323e51", "#a0acb6", "tank"),
    "layer-thermal": ("#6d5b7f", "#433750", "#a68db8", "pajamas"),
    "layer-cotton": ("#8e7276", "#664f66", "#d5afa5", "tee"),
}
BOTTOMS = {
    "gym": ("#393541", "#24212a", "#7c6a8d", "leggings"),
    "gym-jacket": ("#292638", "#201c2a", "#a889bf", "leggings"),
    "gym-teal": ("#444d55", "#34333d", "#7babad", "joggers"),
    "business": ("#585666", "#32313e", "#827387", "trousers"),
    "business-navy": ("#4b5671", "#30364b", "#8494a9", "trousers"),
    "business-skirt": ("#57465e", "#382f43", "#9e7f92", "skirt"),
    "casual": ("#586d91", "#343d5a", "#8398b3", "jeans"),
    "casual-hoodie": ("#59605e", "#383c45", "#89978b", "joggers"),
    "casual-dress": ("#b17457", "#764655", "#e6ad79", "dress"),
    "sleep": ("#8673a2", "#56466d", "#c6acd7", "pajamas"),
    "sleep-robe": ("#ab7480", "#6b4b6f", "#dfabaa", "robe"),
    "sleep-set": ("#577384", "#35495e", "#9fb9bc", "shorts"),
    "layer-bike": ("#4a535e", "#30333e", "#97a5b4", "shorts"),
    "layer-thermal": ("#6d5b7f", "#433750", "#a68db8", "leggings"),
    "layer-cotton": ("#8e7276", "#664f66", "#d5afa5", "pajamas"),
}


@dataclass(frozen=True)
class Pose:
    x: int = 0
    y: int = 0
    tilt: int = 0
    face: str = "down"
    # Coordinates are elbow/wrist, or knee/ankle, relative to the torso.
    arms: tuple = (((32, 83), (33, 103)), ((78, 83), (80, 102)))
    legs: tuple = (((46, 128), (43, 158)), ((65, 128), (69, 158)))


def action(clip, i):
    sway = (0, 1, 1, 0, 0, -1, -1, 0)[i]
    swing = (0, 7, 12, 7, 0, -7, -12, -7)[i]
    opposite = -swing
    idle = Pose(y=(0, 1, 1, 0)[i % 4])
    if clip.startswith("talk"):
        return replace(idle, arms=(idle.arms[0], ((78, 83), (81 + i * 2, 102 - i * 4))))
    if clip == "idle":
        return idle
    if clip in ("left", "right", "up", "down", "jogging", "enter", "exit"):
        stride = 2 if clip == "jogging" else 1
        if clip in ("enter", "exit"):
            travel = (-18 + 4 * i) if clip == "enter" else 4 * i
            facing = "right"
        else:
            travel = 0
            facing = "right" if clip == "jogging" else clip
        return Pose(x=travel, y=-abs(sway) * stride, tilt=3 * (clip == "jogging"), face=facing,
                    arms=(((35 + swing, 84), (33 + swing * stride, 99 - abs(swing) // 2)),
                          ((75 - swing, 84), (80 - swing * stride, 98 - abs(swing) // 2))),
                    legs=(((46 - swing // 2, 127), (43 - swing * stride, 158 - max(swing, 0))),
                          ((63 - opposite // 2, 127), (67 - opposite * stride, 158 - max(opposite, 0)))))
    if clip == "squats":
        depth = (0, 5, 12, 24, 24, 12, 5, 0)[i]
        return Pose(y=depth, tilt=depth // 4,
                    arms=(((29, 71), (30, 57)), ((83, 71), (82, 57))),
                    legs=(((45 - depth // 2, 129 - depth // 2), (36, 158 - depth)),
                          ((67 + depth // 2, 129 - depth // 2), (75, 158 - depth))))
    if clip in ("stationary_cycling", "cycling"):
        angle = i * math.tau / 8
        pedal = (round(14 * math.cos(angle)), round(11 * math.sin(angle)))
        shift = sway if clip == "cycling" else 0
        return Pose(x=shift - 5, y=-1 + abs(sway), tilt=10, face="right",
                    arms=(((77, 74), (96, 78)), ((85, 73), (97, 76))),
                    legs=(((67 + pedal[0] // 2, 125 + pedal[1]), (64 + pedal[0], 145 + pedal[1])),
                          ((67 - pedal[0] // 2, 125 - pedal[1]), (64 - pedal[0], 145 - pedal[1]))))
    lift = (0, 3, 8, 16, 23, 16, 8, 3)[i]
    if clip == "curls":
        return replace(idle, arms=(((33, 85), (25 + lift // 3, 103 - lift * 2)),
                                   ((78, 85), (84 - lift // 3, 103 - lift * 2))))
    if clip == "lateral_raises":
        return replace(idle, arms=(((32 - lift // 2, 83 - lift), (34 - lift, 103 - lift * 2)),
                                   ((78 + lift // 2, 83 - lift), (80 + lift, 103 - lift * 2))))
    if clip == "triceps":
        return replace(idle, arms=(((31, 42), (39 + lift // 2, 41 - lift)),
                                   ((78, 42), (70 - lift // 2, 41 - lift))))
    if clip in ("remove_outer", "shirt"):
        # Independent gestures: grasp the hem, lift, handle the garment, settle.
        # A shirt is not put on by simply reversing a walking or removal pose.
        removal = (
            (((32, 82), (46, 96)), ((79, 82), (66, 96))),
            (((30, 73), (44, 78)), ((81, 73), (68, 78))),
            (((31, 49), (43, 38)), ((81, 49), (69, 38))),
            (((30, 65), (38, 80)), ((77, 65), (58, 80))),
            (((32, 82), (33, 101)), ((78, 82), (79, 101))),
            idle.arms,
        )
        dressing = (
            (((31, 82), (42, 98)), ((80, 82), (70, 98))),
            (((31, 69), (43, 72)), ((80, 69), (69, 72))),
            (((30, 44), (43, 33)), ((82, 44), (69, 33))),
            (((31, 57), (44, 63)), ((81, 57), (68, 63))),
            (((32, 81), (45, 93)), ((79, 81), (67, 93))),
            idle.arms,
        )
        return replace(idle, y=0, arms=(removal if clip == "remove_outer" else dressing)[i])
    if clip in ("remove_lower", "put_on_lower"):
        depth = (0, 6, 13, 11, 5, 0) if clip == "remove_lower" else (12, 14, 9, 5, 2, 0)
        lean = depth[i]
        if i == 5:
            return replace(idle, y=0)
        # Keep the soles planted as the torso bends; hands follow the waistband.
        return Pose(y=lean, tilt=lean,
                    arms=(((38, 83), (44, 101 + lean)), ((74, 83), (68, 101 + lean))),
                    legs=(((46 - lean // 3, 128 - lean // 2), (43, 158 - lean)),
                          ((65 + lean // 3, 128 - lean // 2), (69, 158 - lean))))
    if clip == "adjust":
        return replace(idle, tilt=(0, 2, 4, -3, -1, 0)[i],
                       arms=(((33, 78), (47 - i * 2, 70 + i * 6)),
                             ((78, 80), (61 + i * 2, 72 + i * 5))))
    if clip == "shower_controls":
        return Pose(x=-12, tilt=i, face="right",
                    arms=(((33, 80), (39, 95)), ((78, 73), (87 + i * 2, 81 - i * 4))))
    if clip == "dry":
        # Planted stance; wrists define the two ends of the folded towel.
        # Shoulder, collarbone, neck, other shoulder, forearm, settle.
        drying = (
            Pose(tilt=-2, arms=(((31, 71), (45, 59)), ((79, 84), (66, 88)))),
            Pose(tilt=-1, arms=(((32, 76), (49, 71)), ((78, 77), (60, 70)))),
            Pose(tilt=0, arms=(((33, 58), (47, 42)), ((78, 60), (63, 47)))),
            Pose(tilt=2, arms=(((33, 77), (50, 70)), ((78, 71), (66, 57)))),
            Pose(tilt=1, arms=(((32, 83), (49, 91)), ((78, 76), (61, 83)))),
            Pose(tilt=0, arms=(((32, 80), (42, 88)), ((79, 80), (69, 88)))),
        )
        return drying[i]
    return idle


def load_faces():
    path = ART.parent / "mia-portrait.png.b64"
    data = Image.open(io.BytesIO(base64.b64decode(path.read_text()))).convert("RGBA")
    mask = Image.new("L", (96, 96))
    ImageDraw.Draw(mask).polygon([(14, 4), (54, 0), (74, 15), (79, 34), (69, 50), (66, 61),
                                  (59, 68), (46, 64), (45, 57), (34, 61), (27, 63), (9, 63),
                                  (5, 46), (8, 28)], fill=255)
    result = []
    for index in range(4):
        head = data.crop((96 * index, 0, 96 * (index + 1), 96))
        alpha = head.getchannel("A")
        head.putalpha(Image.composite(alpha, Image.new("L", head.size), mask))
        result.append(head.crop((5, 0, 80, 69)).resize((60, 55), Image.Resampling.NEAREST))
    return result


def tapered(draw, a, b, r1, r2, fill, shade=None):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1
    ux, uy = dy / length, -dx / length
    def side(point, radius):
        return (round(point[0] + ux * radius), round(point[1] + uy * radius))
    draw.polygon((side(a, r1), side(b, r2), side(b, -r2), side(a, -r1)), fill=fill, outline=INK)
    if shade:
        draw.line((side(a, r1 - 1), side(b, r2 - 1)), fill=shade, width=2)


def round_joint(draw, point, radius, fill):
    x, y = point
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=fill, outline=INK)


def room(draw, i):
    draw.rounded_rectangle((1, 2, 110, 173), radius=7, fill="#273a48", outline="#87aeb4", width=2)
    for y in range(14, 144, 17):
        draw.line((3, y, 108, y), fill="#3a515d")
        for x in range(8 + (y % 2) * 11, 105, 22):
            draw.line((x, y, x, y+17), fill="#354b58")
    draw.rectangle((3, 145, 108, 170), fill="#465866")
    draw.line((3, 145, 108, 145), fill="#849ba5", width=2)
    draw.rectangle((9, 24, 26, 141), fill="#1c313d", outline="#607885", width=2)
    draw.rectangle((19, 76, 22, 82), fill="#b28975")
    draw.line((77, 38, 100, 38, 100, 80), fill="#a6b9b8", width=2)
    draw.polygon(((75, 38), (84, 38), (83, 43), (73, 43)), fill="#bbd2d2", outline="#527583")
    draw.ellipse((96, 79, 104, 87), fill="#d2dbd2", outline="#537680")

def shower(image, draw, heads, i):
    room(draw, i)
    head = heads[0].resize((44, 40), Image.Resampling.NEAREST)
    image.alpha_composite(head, (48 + (i % 4), 27 + (i % 3)))
    draw.ellipse((70+i, 44+(i%4), 79+i, 54+(i%4)), fill=SKIN, outline=INK)
    for k in range(16):
        x, y = 72 + (k * 7 % 21), 44 + (k * 13 + 4 * i) % 21
        draw.line((x, y, x - 2, y + 5), fill=("#7295a9", "#a3c1c3")[k % 2])
    # Only the head and a raised hand can be seen above this opaque screen.
    draw.rounded_rectangle((39, 62, 98, 150), radius=4, fill="#4d7180", outline="#7696a6", width=2)
    for x in range(46, 99, 8):
        draw.line((x, 66, x - 4, 147), fill="#628491", width=2)
    for k in range(7):
        x, y = 47 + 7*k + (i % 3), 69 + (k * 11 - 5 * i) % 73
        draw.arc((x-6, y-9, x+5, y+5), 90, 300, fill="#98b0b6")
    draw.line((36, 62, 100, 62), fill="#b8c6ca", width=2)


def head_for(image, draw, heads, body, pose, mouth):
    x, y = body((29, 3))
    if pose.face == "up":
        draw.polygon([(x+8,y+11),(x+27,y+2),(x+46,y+8),(x+54,y+23),
                      (x+52,y+45),(x+45,y+52),(x+22,y+50),(x+9,y+56),(x+4,y+42)], fill=HAIR, outline=INK)
        for dx, dy in ((14, 10), (18, 12), (22, 15)):
            draw.line((x+dx,y+dy,x+34,y+14,x+46,y+29,x+40,y+42), fill=HAIR_LIGHT, width=2)
    else:
        head = heads[mouth]
        if pose.face == "left":
            head = head.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            x -= 4
        elif pose.face == "right":
            x += 3
        image.alpha_composite(head, (x, y))


def body_art(image, draw, heads, pose, top, bottom, mouth):
    front, shade, accent, cut = top
    pants, seam, trim, lower = bottom
    def limb(point):
        return (point[0]+pose.x, point[1]+pose.y)
    def body(point):
        x, y = point
        return limb((x + round(pose.tilt * max(0, 106-y) / 100), y))
    def poly(points, fill, outline=None):
        draw.polygon([body(point) for point in points], fill=fill, outline=outline)
    def line(points, fill, width=1):
        draw.line([body(point) for point in points], fill=fill, width=width)

    for side in (1, 0):
        knee, foot = map(limb, pose.legs[side])
        hip = body((47 if not side else 65, 101))
        shorts = lower in ("shorts", "skirt", "dress", "robe")
        tapered(draw, knee, foot, 7, 5, SKIN if shorts else pants, SKIN_SHADE if shorts else seam)
        tapered(draw, hip, knee, 9, 7, pants, seam)
        if lower in ("leggings", "joggers", "jeans", "pajamas"):
            draw.line((hip[0]+4, hip[1]+8, knee[0]+4, knee[1], foot[0]+3, foot[1]-3), fill=trim)
        x, y = foot
        draw.polygon(((x-6,y-4),(x+5,y-4),(x+9,y+3),(x+9,y+6),(x-7,y+6),(x-8,y+3)), fill=INK)
        draw.line((x-6, y+4, x+7, y+4), fill="#cfc2c4" if lower != "trousers" else "#84758a", width=2)
    if lower in ("skirt", "dress", "robe"):
        hem = 127 if lower == "skirt" else 138
        y = hem - (pose.y // 3)
        poly(((42,92),(70,92),(75,y-10),(79,y-1),(46,y+2),(34,y-1)), pants, INK)
        poly(((42,98),(45,122),(40,y),(35,y-2)), seam)
        line(((47,105),(50,y-2)), trim)
        line(((66,105),(72,y-4)), seam, 2)
        line(((37,y-1),(54,y),(75,y-2)), trim)

    for side in (1, 0):
        elbow, hand = map(limb, pose.arms[side])
        shoulder = body((39 if not side else 73, 56))
        long_sleeve = cut in ("jacket", "suit", "blazer", "blouse", "hoodie", "pajamas", "robe")
        sleeveless = cut in ("tank", "base", "night", "dress")
        tapered(draw, shoulder, elbow, 7, 5, SKIN if sleeveless else front, SKIN_SHADE if sleeveless else shade)
        tapered(draw, elbow, hand, 5, 3, front if long_sleeve else SKIN, shade if long_sleeve else SKIN_SHADE)
        round_joint(draw, hand, 4, SKIN)
        draw.point((hand[0]-1,hand[1]-1), fill=SKIN_LIGHT)

    poly(((47,45),(63,43),(67,57),(55,62),(44,56)), SKIN, INK)
    poly(((38,55),(47,52),(54,57),(64,52),(73,55),(70,71),(66,84),(71,101),
          (61,104),(49,101),(41,102),(45,85),(39,70)), front, INK)
    poly(((39,62),(46,67),(49,84),(45,97),(42,101),(45,83)), shade)
    poly(((70,57),(73,56),(69,75),(65,84),(69,98),(65,97),(61,83),(65,70)), shade)
    line(((45,95),(56,97),(68,94)), accent)
    if pose.face != "up":
        if cut in ("jacket", "suit", "blazer", "robe", "pajamas"):
            poly(((45,53),(54,57),(64,52),(63,65),(57,77),(51,69)), accent, shade)
            line(((56,69),(56,91)), shade, 2)
            for y in (77, 84, 91):
                line(((57,y),(58,y)), accent)
            if cut == "robe":
                line(((44,87),(56,90),(68,88)), accent, 3)
        elif cut == "hoodie":
            line(((47,54),(54,62),(63,54)), accent, 2)
            line(((54,62),(51,74)), accent)
            line(((59,62),(61,74)), accent)
            poly(((50,82),(63,82),(66,90),(48,90)), shade)
        elif cut == "blouse":
            line(((46,55),(52,62),(55,58),(59,62),(65,53)), accent)
            line(((55,63),(55,94)), shade)
        else:
            line(((46,54),(50,59),(57,62),(65,53)), accent, 2)
            if cut in ("tank", "tee", "night"):
                line(((55,71),(61,71)), accent, 2)
                line(((56,73),(59,73)), accent)
    head_for(image, draw, heads, body, pose, mouth)
    return body, limb


def props(draw, clip, i, body, limb, pose, outfit):
    if clip in ("squats", "curls", "lateral_raises", "triceps"):
        hands = [limb(arm[1]) for arm in pose.arms]
        if clip in ("squats", "triceps"):
            a, b = hands
            draw.line((a, b), fill=STEEL, width=2)
        for x, y in hands:
            width = 5 if clip == "squats" else 3
            draw.rounded_rectangle((x-width,y-5,x+width,y+4), radius=2, fill=RIM, outline=INK)
            draw.line((x-width+1,y-3,x+width-1,y-3), fill=STEEL)
    elif clip in ("cycling", "stationary_cycling"):
        x = pose.x + 58
        y = 136
        if clip == "cycling":
            for center in (x-26, x+29):
                draw.ellipse((center-16,y-16,center+16,y+16), outline=INK, width=4)
                draw.ellipse((center-13,y-13,center+13,y+13), outline=STEEL)
                angle = i*math.tau/8
                for j in range(4):
                    a = angle + math.tau*j/4
                    draw.line((center,y,center+round(math.cos(a)*12),y+round(math.sin(a)*12)), fill=RIM)
            draw.line(((x-26,y),(x-10,y-27),(x+19,y-22),(x+29,y),(x,y+2),(x-10,y-27)), fill="#817ac0", width=3)
            draw.line(((x+19,y-22),(x+31,y-66),(x+42,y-66)), fill=RIM, width=4)
        else:
            draw.rounded_rectangle((x-22,y-21,x+21,y+11), radius=12, fill="#414755", outline=INK, width=2)
            draw.ellipse((x-6,y-15,x+13,y+4), fill=RIM, outline=STEEL, width=2)
            draw.line(((x-28,y+17),(x+39,y+17),(x+29,y-66)), fill="#8a7bc8", width=4)
            draw.line(((x+25,y-68),(x+43,y-68)), fill=INK, width=4)
        draw.line(((x-16,y-27),(x+4,y-27)), fill=INK, width=4)
    elif clip == "dry":
        # Follow the actual grip axis rather than an axis-aligned rectangle.
        left, right = [limb(arm[1]) for arm in pose.arms]
        color, shadow, highlight, _ = TOWEL
        dx, dy = right[0]-left[0], right[1]-left[1]
        length = math.hypot(dx, dy) or 1
        ux, uy = dx/length, dy/length
        nx, ny = -uy, ux
        depth = (12, 13, 10, 12, 15, 13)[i]
        def cloth(t, offset):
            return (round(left[0] + ux*t + nx*offset),
                    round(left[1] + uy*t + ny*offset))
        outline = [cloth(-4,-4), cloth(length*.5,-5), cloth(length+4,-4),
                   cloth(length+3,depth-2), cloth(length*.55,depth+2), cloth(-3,depth)]
        draw.polygon(outline, fill=color, outline=INK)
        draw.line((cloth(-1,-1), cloth(length*.5,-2), cloth(length+1,-1)),
                  fill=highlight, width=2)
        draw.line((cloth(0,depth-3), cloth(length*.55,depth-1), cloth(length,depth-4)),
                  fill=shadow, width=2)
        draw.line((cloth(length*.33,2), cloth(length*.46,depth-3)), fill=shadow)
        # Put fingertips back over the fabric; hands remain attached to wrists.
        for x, y in (left, right):
            draw.ellipse((x-2,y-2,x+2,y+2), fill=SKIN, outline=SKIN_SHADE)
            draw.point((x-1,y-1), fill=SKIN_LIGHT)
    elif clip in ("remove_outer", "put_on_lower", "shirt"):
        left, right = [limb(arm[1]) for arm in pose.arms]
        x, y = min(left[0], right[0]), min(left[1], right[1])
        w = max(12, abs(right[0] - left[0]))
        color, shadow, highlight, _ = TOPS[outfit] if clip != "put_on_lower" else BOTTOMS[outfit]
        # A one-piece garment is handled in the upper-garment stage; do not
        # display a separate pair of trousers for a dress or robe.
        one_piece = TOPS[outfit][3] in ("dress", "robe")
        if (clip in ("remove_outer", "shirt") and i < 4) or (clip == "put_on_lower" and i < 3 and not one_piece):
            if clip == "put_on_lower":
                draw.polygon(((x,y),(x+w,y),(x+w-1,y+27),(x+w//2+2,y+26),
                              (x+w//2,y+10),(x+w//2-2,y+26),(x-1,y+25)), fill=color, outline=INK)
            elif clip in ("shirt", "remove_outer"):
                # Recognizable held garment with sleeves, neckline and hem.
                # All intermediate character layers remain covered.
                mid = x + w // 2
                hem = 27 if one_piece else 17
                draw.polygon(((x-5,y+3),(x+3,y),(mid-4,y),(mid,y+4),
                              (mid+4,y),(x+w-3,y),(x+w+5,y+3),
                              (x+w+2,y+9),(x+w-2,y+7),(x+w-1,y+hem),
                              (x+1,y+hem),(x+2,y+7),(x-2,y+9)),
                             fill=color, outline=INK)
            draw.line((x+3,y+5,x+w-4,y+4), fill=highlight)
            draw.line((x+2,y+13,x+w-2,y+14), fill=shadow)
            for hx, hy in (left, right):
                draw.ellipse((hx-2,hy-2,hx+2,hy+2), fill=SKIN, outline=SKIN_SHADE)


def wardrobe_layers(outfit, clip, i):
    """Keep covered layers continuous across the entire wardrobe transaction."""
    top, bottom = TOPS[outfit], BOTTOMS[outfit]
    one_piece = top[3] in ("dress", "robe")
    if clip == "remove_outer":
        if i >= 2:
            top = BASE
            if one_piece:
                bottom = BASE
    elif clip == "remove_lower":
        top = BASE
        if one_piece or i >= 2:
            bottom = BASE
    elif clip == "put_on_lower":
        top = BASE
        if one_piece or i < 3:
            bottom = BASE
    elif clip == "shirt":
        if i < 4:
            top = BASE
            if one_piece:
                bottom = BASE
    elif clip == "shower_controls":
        top = bottom = BASE
    elif clip == "dry":
        top = bottom = TOWEL
    return top, bottom


def frame_for(heads, outfit, clip, i):
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    pose = action(clip, i)
    if clip == "private":
        shower(image, draw, heads, i)
        return image
    if clip in ("enter", "exit", "shower_controls", "dry"):
        room(draw, i)
    else:
        draw.ellipse((24, 161, 87, 170), fill="#292331")
        draw.ellipse((35, 162, 76, 167), fill="#3d3448")
    top, bottom = wardrobe_layers(outfit, clip, i)
    if clip in ("cycling", "stationary_cycling"):
        # Draw wheels and frame behind the body. Hands and feet stay in front.
        props(draw, clip, i, None, None, pose, outfit)
    body, limb = body_art(image, draw, heads, pose, top, bottom, int(clip[-1]) if clip.startswith("talk") else 0)
    if clip not in ("cycling", "stationary_cycling"):
        props(draw, clip, i, body, limb, pose, outfit)
    return image


# Keep unrelated artist-authored or legacy cells byte-for-byte at the pixel
# level during a wardrobe-only build. The full builder remains available.
WARDROBE_REBUILD_CLIPS = frozenset(("remove_outer", "remove_lower",
                                    "put_on_lower", "shirt", "adjust", "dry"))

def main(wardrobe_only=False):
    ART.mkdir(parents=True, exist_ok=True)
    if not wardrobe_only:
        bathroom = Image.new("RGBA", (WIDTH, HEIGHT))
        room(ImageDraw.Draw(bathroom), 0)
        bathroom.save(BATHROOM_ASSET, optimize=True)
    heads = load_faces()
    for outfit in OUTFITS:
        path = ART / (outfit + ".png")
        if wardrobe_only:
            with Image.open(path) as existing:
                sheet = existing.convert("RGBA")
            if sheet.size != (COLUMNS * WIDTH, ROWS * HEIGHT):
                raise ValueError(f"Invalid source atlas: {path}")
        else:
            sheet = Image.new("RGBA", (COLUMNS * WIDTH, ROWS * HEIGHT))
        for clip, i in FRAMES:
            if wardrobe_only and clip not in WARDROBE_REBUILD_CLIPS:
                continue
            pos = FRAME_INDEX[clip, i]
            origin = ((pos % COLUMNS) * WIDTH, (pos // COLUMNS) * HEIGHT)
            # Replace the entire cell, including transparent pixels. An
            # alpha-composite would leave fragments of the old silhouette.
            sheet.paste(frame_for(heads, outfit, clip, i), origin)
        sheet.save(path, optimize=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wardrobe-only", action="store_true",
                        help="Replace only covered dressing and towel cells in existing atlases.")
    main(parser.parse_args().wardrobe_only)
