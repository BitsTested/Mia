"""Register the approved illustrated face and hair against a rendered body cell."""

from collections import deque

import numpy as np
from PIL import Image


def _connected_portrait(mask, scalp, top):
    """Keep only the ink connected to the crown of the approved sprite."""
    rows, columns = np.nonzero(mask)
    if not len(rows):
        raise ValueError("The approved cell has no recognizable portrait")
    first = int(np.argmin((rows - top) ** 2 + (columns - scalp) ** 2))
    selected = np.zeros(mask.shape, dtype=bool)
    start = (rows[first], columns[first])
    queue = deque([start])
    selected[start] = True
    height, width = mask.shape
    while queue:
        row, column = queue.popleft()
        for y in range(max(0, row - 1), min(height, row + 2)):
            for x in range(max(0, column - 1), min(width, column + 2)):
                if mask[y, x] and not selected[y, x]:
                    selected[y, x] = True
                    queue.append((y, x))
    return selected


def _restore_tiny_ink_gaps(mask, allowed):
    height, width = mask.shape
    padded = np.pad(mask, 1)
    neighbors = np.zeros(mask.shape, dtype=np.uint8)
    for py in range(3):
        for px in range(3):
            if (py, px) != (1, 1):
                neighbors += padded[py:py + height, px:px + width]
    return mask | (allowed & (neighbors >= 7))


def approved_portrait(cell, clip):
    """Extract the original pixel portrait with its donor neck anchor."""
    rgba = np.array(cell.convert("RGBA"))
    height, width = rgba.shape[:2]
    y, x = np.indices((height, width))
    red, green, blue = rgba[:, :, :3].astype(np.int16).transpose(2, 0, 1)
    ink = rgba[:, :, 3] >= 128
    central_ink = ink & (x >= 23) & (x <= width - 23)
    occupied = y[central_ink]
    if not occupied.size:
        raise ValueError("The approved cell is missing its head silhouette")
    top = int(occupied.min())
    row = y - top
    scalp = float(np.median(x[central_ink & (row < 6)]))
    center = np.abs(x - scalp) <= 35
    face_skin = (red >= 185) & (green >= 120) & (red - green >= 15) & (green - blue >= 15)
    face = x[ink & center & face_skin & (row >= 13) & (row <= 31)]
    face_center = float(np.median(face)) if face.size else scalp
    face_to_neck = {"left": 6, "right": -6, "down": -1}
    neck_x = scalp if clip == "up" else face_center + face_to_neck.get(clip, -4)
    neck_y = top + (41 if clip in {"up", "left", "right"} else 38)

    # Violet gym clothing and equipment can touch the hair or neck in the atlas.
    gym_ink = (blue >= 43) & (blue >= red - 5) & (blue >= green + 5)
    head = (row <= 31) & (np.abs(x - scalp) <= 39)
    jaw = (row <= 36) & (np.abs(x - face_center) <= 14)
    skin = (red > 100) & (red - blue > 28) & (green - blue > 8)
    throat = (y <= neck_y + 3) & (np.abs(x - neck_x) <= 7) & skin
    brown = (red - blue > 9) & (red - green > 5) & ((green < 113) | (red < 175))
    if clip == "up":
        swept_side = np.abs(x - scalp) <= 33
    elif clip == "left":
        swept_side = (x >= neck_x + 4) & (x <= scalp + 34)
    elif clip == "down":
        swept_side = (np.abs(x - scalp) <= 36) & (np.abs(x - neck_x) > 12)
    else:
        swept_side = (x <= neck_x - 4) & (x >= scalp - 42)
    locks = swept_side & brown & (row <= (74 if clip == "up" else 62))
    if clip == "squats":
        # The bar crosses the lower portrait on this clip. Keep the cap and
        # jaw above the bar, with only the hair that clears the shoulder.
        head = (row <= 27) & (np.abs(x - scalp) <= 27)
        jaw = (row <= 35) & (np.abs(x - face_center) <= 12)
        locks &= (row <= 36) & (x >= scalp - 26)
    elif clip in {"stationary_cycling", "curls"}:
        locks &= (row <= 55) & (x <= neck_x - 8)
    if clip == "up":
        # In rear views, cool violet pixels inside the upper silhouette are
        # painted hair shadows. Use the swept silhouette here, then tighten
        # the lower crop as shoulders and gym clothing enter the source cell.
        away = np.abs(x - scalp)
        rear_mass = ((row <= 57) & (away <= 35)) | ((row <= 70) & (away <= 24))
        rear_tips = locks & (away <= 30) & ~gym_ink
        mask = ink & (rear_mass | rear_tips)
        mask = _restore_tiny_ink_gaps(mask, ink & (row <= 71) & (away <= 28))
    else:
        mask = ink & ~gym_ink & (head | jaw | throat | locks)
    selected = _connected_portrait(mask, scalp, top)
    rgba[~selected] = 0
    extracted = Image.fromarray(rgba)
    left, upper, right, lower = extracted.getchannel("A").getbbox()
    return extracted.crop((left, upper, right, lower)), (neck_x - left, neck_y - upper)


def composite_portrait(sprite, approved_cell, crown, neck, clip):
    """Replace the rig head at a projected crown and neck with the approved sprite portrait."""
    portrait, (anchor_x, anchor_y) = approved_portrait(approved_cell, clip)
    neck_x, neck_y = neck
    crown_x, crown_y = crown
    skull_height = max(8, neck_y - crown_y)

    # Preserve original pixel proportions whenever possible. Limit the height
    # near the top of the cell so tall poses retain their complete silhouette.
    scale = min(1.0, max(0.1, (neck_y - 2) / anchor_y))
    width = max(1, round(portrait.width * scale))
    height = max(1, round(portrait.height * scale))
    if portrait.size != (width, height):
        portrait = portrait.resize((width, height), Image.Resampling.NEAREST)
    paste_x = round(neck_x - anchor_x * scale)
    paste_y = round(neck_y - anchor_y * scale)
    paste_x = max(1, min(paste_x, sprite.width - portrait.width - 1))
    paste_y = max(1, min(paste_y, sprite.height - portrait.height - 1))

    rgba = np.array(sprite.convert("RGBA"))
    y, x = np.indices(rgba.shape[:2])
    progress = np.clip((y - crown_y) / skull_height, 0, 1)
    bald_axis = crown_x + (neck_x - crown_x) * progress
    head_region = (y < neck_y - 1) & (np.abs(x - bald_axis) <= skull_height * .56 + 3)
    rgba[head_region] = 0
    body = Image.fromarray(rgba)

    # Grade only the bottom of the painted throat against the render. The
    # original lips, eyes, face shading, and highlight pixels remain intact.
    seam = (np.abs(x - neck_x) < 5) & (y >= neck_y) & (y < neck_y + 5) & (rgba[:, :, 3] == 255)
    if clip != "up" and np.any(seam):
        target = np.median(rgba[seam, :3], axis=0)
        pixels = np.array(portrait)
        py, px = np.indices(pixels.shape[:2])
        red, green, blue = pixels[:, :, :3].astype(np.int16).transpose(2, 0, 1)
        skin = (red > 100) & (red - blue > 28) & (green - blue > 8)
        band = (np.abs(px + paste_x - neck_x) <= 7) & (py + paste_y >= neck_y - 4)
        band &= skin & (pixels[:, :, 3] > 0)
        strength = np.clip((py[band] + paste_y - neck_y + 4) / 8, 0, .66)
        pixels[band, :3] = np.rint(pixels[band, :3] * (1 - strength[:, None]) + target * strength[:, None])
        portrait = Image.fromarray(pixels)
    body.alpha_composite(portrait, (paste_x, paste_y))
    return body
