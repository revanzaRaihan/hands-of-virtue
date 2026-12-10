import os
import sys
import math
import random
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]

OUTLINE      = (10, 10, 14, 255)

# High dark forest palette (no sky)
FOREST_DEEP  = (10, 14, 16, 255)
FOREST_DARK  = (16, 22, 24, 255)
FOREST_MID   = (24, 34, 34, 255)
FOREST_TRUNK = (18, 16, 18, 255)
FOREST_BARK  = (32, 28, 26, 255)
FOREST_MIST  = (46, 56, 54, 255)

GRASS_DARK   = (14, 20, 18, 255)
GRASS_MID    = (22, 34, 28, 255)
GRASS_LIGHT  = (36, 52, 40, 255)
GRASS_RIM    = (74, 92, 66, 255)

SIL_DARK     = (12, 14, 18, 255)
SIL_MID      = (22, 24, 30, 255)
SIL_RIM      = (112, 124, 118, 255)
LADY_CLOAK   = (38, 20, 24, 255)
LADY_RIM     = (176, 128, 96, 255)

# Joulupukki palette
GOD_OUT      = (8, 8, 12, 255)
GOD_DEEP     = (16, 18, 24, 255)
GOD_DARK     = (26, 30, 38, 255)
GOD_MID      = (46, 52, 62, 255)
GOD_LIGHT    = (78, 86, 98, 255)
GOD_RIM      = (168, 162, 142, 255)
GOD_HORN_DK  = (72, 66, 58, 255)
GOD_HORN     = (124, 116, 100, 255)
GOD_HORN_HI  = (196, 186, 158, 255)
GOD_NAIL_DK  = (136, 128, 112, 255)
GOD_NAIL_HI  = (232, 224, 198, 255)
GOD_EYE_GLOW = (255, 192, 86, 255)
GOD_EYE_CORE = (255, 248, 212, 255)

# Floating player hands palette
SKIN_OUT     = (24, 14, 14, 255)
SKIN_DARK    = (132, 84, 66, 255)
SKIN_MID     = (188, 134, 108, 255)
SKIN_LIGHT   = (234, 186, 154, 255)
WRIST_BAND   = (68, 44, 34, 255)
WRIST_HI     = (114, 76, 54, 255)


def put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def fill_rect(px, w, h, x0, y0, x1, y1, col):
    for y in range(max(0, int(y0)), min(h, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(w, int(x1) + 1)):
            px[x, y] = col


def fill_ellipse(px, w, h, cx, cy, rx, ry, col):
    for y in range(max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))):
            if rx > 0 and ry > 0:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    px[x, y] = col


def draw_line_thick(px, w, h, x0, y0, x1, y1, radius, col):
    dist = max(1, int(math.hypot(x1 - x0, y1 - y0)))
    for i in range(dist + 1):
        t = i / dist
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t
        fill_ellipse(px, w, h, cx, cy, radius, radius, col)


def generate_forest_bg(out_path, scale=4):
    """High dark forest canopy & towering trunks, zero sky, dim pale/warm mist."""
    w, h = 320, 180
    img = Image.new("RGBA", (w, h), FOREST_DEEP)
    px = img.load()
    rng = random.Random(303)

    # 1. Deep forest atmosphere (pale cold mist in upper-mid, dark canopy at top)
    for y in range(h):
        for x in range(w):
            bayer = BAYER_4X4[y % 4][x % 4] / 16.0
            dist_c = math.hypot((x - 160) / 150.0, (y - 84) / 96.0)
            if dist_c < 0.55 + bayer * 0.14:
                px[x, y] = FOREST_MID
            elif dist_c < 0.88 + bayer * 0.14:
                px[x, y] = FOREST_DARK
            else:
                px[x, y] = FOREST_DEEP

    # 2. Distant tall tree trunks (pale silhouette layer)
    for tx in range(6, w, 14):
        tw = rng.randint(4, 8)
        x0 = tx + rng.randint(-3, 3)
        fill_rect(px, w, h, x0, 0, x0 + tw, 148, FOREST_DARK)
        # Subtle pale mist rim on trunk edge facing center
        rim_x = x0 + tw if x0 < 160 else x0
        for y in range(18, 142, 2):
            put(px, w, h, rim_x, y, FOREST_MIST)

    # 3. High canopy boughs hanging from top (blocks all sky)
    for cx in range(-10, w + 20, 18):
        cy = rng.randint(-4, 18)
        rx = rng.randint(16, 28)
        ry = rng.randint(12, 22)
        fill_ellipse(px, w, h, cx, cy, rx, ry, FOREST_DEEP)
        fill_ellipse(px, w, h, cx, cy - 4, rx * 0.8, ry * 0.7, OUTLINE)

    # 4. Towering foreground-side dark trunks framing left & right
    side_trunks = [
        (0, 22), (28, 14), (56, 10),
        (254, 10), (278, 14), (298, 22),
    ]
    for x0, tw in side_trunks:
        fill_rect(px, w, h, x0, 0, x0 + tw, 155, FOREST_TRUNK)
        # Bark grain
        for y in range(0, 155, 5):
            bx = x0 + rng.randint(2, max(2, tw - 3))
            fill_rect(px, w, h, bx, y, bx + 1, y + 3, FOREST_BARK)
        # Pine branches jutting inward
        side = 1 if x0 < 160 else -1
        for by in range(12, 118, 16):
            blen = rng.randint(14, 30)
            draw_line_thick(px, w, h, x0 + (tw if side == 1 else 0), by, x0 + (tw if side == 1 else 0) + side * blen, by + 6, 2.2, FOREST_DEEP)

    # 5. Low misty forest undergrowth
    for y in range(114, 146):
        t = (y - 114) / 32.0
        for x in range(w):
            bayer = BAYER_4X4[y % 4][x % 4] / 16.0
            if t > 0.35 and (1.0 - abs(x - 160) / 160.0) * t > bayer * 0.85:
                px[x, y] = FOREST_MIST

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_boss_body(out_path, scale=4):
    """Separate colossal hunched shoulders & shaggy torso."""
    w, h = 260, 120
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(2026)
    cx = w // 2

    for x in range(8, w - 8):
        dx = (x - cx) / 118.0
        if abs(dx) > 1.0:
            continue
        arch = math.sqrt(max(0.0, 1.0 - dx * dx))
        top_y = int(106 - arch * 82 - math.sin(x * 0.13) * 3.0)
        tuft = rng.randint(-3, 2) if x % 3 == 0 else 0
        top_y = max(4, top_y + tuft)

        for y in range(top_y, h):
            if y == top_y:
                px[x, y] = GOD_OUT
            elif y <= top_y + 3:
                px[x, y] = GOD_RIM if abs(dx) > 0.25 else GOD_LIGHT
            elif y <= top_y + 11:
                px[x, y] = GOD_MID if (x + y) % 3 != 0 else GOD_DARK
            else:
                bayer = BAYER_4X4[y % 4][x % 4] / 16.0
                px[x, y] = GOD_DARK if bayer < 0.32 else GOD_DEEP

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_boss_head(out_path, scale=4):
    """Separate colossal head, curved horns, charms, glowing eyes & ragged beard."""
    w, h = 240, 148
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(4040)

    cx = w // 2
    head_y = 66

    # 1. Massive curved horns
    for side in (-1, 1):
        pts = []
        for i in range(44):
            t = i / 43.0
            hx = cx + side * (22 + math.sin(t * math.pi * 0.72) * 78 - (t ** 2.2) * 18)
            hy = head_y - 14 - (t ** 1.15) * 44 - math.sin(t * math.pi) * 10
            r = max(1.6, 10.5 * (1.0 - t * 0.80))
            pts.append((hx, hy, r))

        for hx, hy, r in pts:
            fill_ellipse(px, w, h, hx, hy, r + 1.8, r + 1.8, GOD_OUT)
        for idx, (hx, hy, r) in enumerate(pts):
            col = GOD_HORN_DK if idx % 4 == 0 else (GOD_HORN_HI if idx % 4 == 2 else GOD_HORN)
            fill_ellipse(px, w, h, hx, hy, r, r, col)
            put(px, w, h, hx, hy - r + 1, GOD_HORN_HI)

        # Hanging charms
        for idx in (18, 29, 38):
            hx, hy, r = pts[idx]
            cord_len = 9 + (idx % 3) * 5
            for dy in range(int(r), int(r) + cord_len):
                put(px, w, h, hx, hy + dy, GOD_OUT)
            fill_rect(px, w, h, hx - 1, hy + r + cord_len, hx + 1, hy + r + cord_len + 4, GOD_OUT)
            put(px, w, h, hx, hy + r + cord_len + 1, GOD_MID)

    # 2. Head & gaunt brow
    fill_ellipse(px, w, h, cx, head_y, 33, 35, GOD_OUT)
    fill_ellipse(px, w, h, cx, head_y, 30, 32, GOD_DEEP)
    fill_ellipse(px, w, h, cx, head_y - 8, 22, 11, GOD_DARK)
    fill_ellipse(px, w, h, cx, head_y - 12, 18, 6, GOD_MID)
    fill_ellipse(px, w, h, cx - 13, head_y + 2, 7, 5, GOD_MID)
    fill_ellipse(px, w, h, cx + 13, head_y + 2, 7, 5, GOD_MID)
    for bx in range(cx - 16, cx + 17, 2):
        put(px, w, h, bx, head_y - 15, GOD_RIM)

    # 3. Deep sockets & piercing warm eyes
    fill_ellipse(px, w, h, cx - 10, head_y - 3, 7, 4.5, GOD_OUT)
    fill_ellipse(px, w, h, cx + 10, head_y - 3, 7, 4.5, GOD_OUT)
    for ex in (cx - 10, cx + 10):
        ey = head_y - 2
        fill_ellipse(px, w, h, ex, ey, 4.2, 2.2, GOD_EYE_GLOW)
        fill_ellipse(px, w, h, ex, ey, 2.2, 1.2, GOD_EYE_CORE)

    # Nose
    fill_rect(px, w, h, cx - 2, head_y - 2, cx + 2, head_y + 7, GOD_MID)
    fill_rect(px, w, h, cx - 1, head_y - 2, cx + 1, head_y + 5, GOD_LIGHT)
    fill_rect(px, w, h, cx - 3, head_y + 7, cx + 3, head_y + 8, GOD_OUT)

    # 4. Long ragged beard
    for bx in range(cx - 28, cx + 29):
        dist = abs(bx - cx) / 28.0
        strand_len = int(66 * (1.0 - dist * 0.52) + math.sin(bx * 0.65) * 6 + rng.randint(-3, 4))
        start_y = head_y + 8 + int(dist * 6)
        for by in range(start_y, min(h - 2, start_y + strand_len)):
            if by == start_y + strand_len - 1 or (bx + by) % 7 == 0:
                col = GOD_OUT
            elif (bx % 4 == 0) and by < start_y + 24:
                col = GOD_MID
            elif by < start_y + 14 and abs(bx - cx) < 12:
                col = GOD_DARK
            else:
                col = GOD_DEEP
            put(px, w, h, bx, by, col)

    fill_ellipse(px, w, h, cx, head_y + 14, 7, 3.2, GOD_OUT)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_boss_claws(out_left, out_right, scale=4):
    """Separate gnarled monster hands clawing side-by-side with long sharp nails."""
    w, h = 68, 72
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    # Back of massive gnarled hand
    fill_ellipse(px, w, h, 34, 24, 21, 15, GOD_OUT)
    fill_ellipse(px, w, h, 34, 24, 18.5, 13, GOD_DEEP)
    fill_ellipse(px, w, h, 32, 21, 14, 8, GOD_DARK)
    fill_ellipse(px, w, h, 30, 18, 9, 4, GOD_MID)
    fill_ellipse(px, w, h, 28, 16, 5, 2, GOD_RIM)

    # 4 arched fingers reaching forward & down with LONG curved nails
    fingers = [
        (16, 24, 10, 38, 8,  54, 6,  66),
        (26, 20, 23, 38, 22, 56, 21, 69),
        (38, 20, 40, 38, 41, 56, 42, 68),
        (49, 24, 54, 38, 57, 52, 59, 63),
    ]
    for kx, ky, jx, jy, tip_x, tip_y, nail_x, nail_y in fingers:
        # Finger outline
        draw_line_thick(px, w, h, kx, ky, jx, jy, 4.4, GOD_OUT)
        draw_line_thick(px, w, h, jx, jy, tip_x, tip_y, 3.6, GOD_OUT)
        # Finger flesh
        draw_line_thick(px, w, h, kx, ky, jx, jy, 3.0, GOD_DARK)
        draw_line_thick(px, w, h, jx, jy, tip_x, tip_y, 2.3, GOD_DARK)
        # Knuckle rim highlight
        fill_ellipse(px, w, h, jx, jy - 1, 2.4, 1.8, GOD_LIGHT)
        put(px, w, h, jx, jy - 2, GOD_RIM)

        # Long sharp pale nail extending past fingertip
        draw_line_thick(px, w, h, tip_x, tip_y, nail_x, nail_y, 2.4, GOD_OUT)
        draw_line_thick(px, w, h, tip_x, tip_y, nail_x, nail_y, 1.3, GOD_NAIL_DK)
        draw_line_thick(px, w, h, tip_x, tip_y, (tip_x + nail_x) * 0.5, (tip_y + nail_y) * 0.5, 1.0, GOD_NAIL_HI)
        put(px, w, h, nail_x, nail_y, GOD_NAIL_HI)

    left_scaled = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    left_scaled.save(out_left)
    left_scaled.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(out_right)


def draw_fallen_person(px, w, h, cx, cy, flip=1, is_lady=False):
    fill_ellipse(px, w, h, cx, cy + 4, 15, 3.5, (8, 10, 12, 255))
    body_col = LADY_CLOAK if is_lady else SIL_DARK
    rim_col = LADY_RIM if is_lady else SIL_RIM

    if is_lady:
        fill_ellipse(px, w, h, cx - flip * 2, cy + 1, 13, 5.5, OUTLINE)
        fill_ellipse(px, w, h, cx - flip * 2, cy + 1, 11.5, 4.5, body_col)
        fill_ellipse(px, w, h, cx + flip * 6, cy - 3, 5.5, 4.5, OUTLINE)
        fill_ellipse(px, w, h, cx + flip * 6, cy - 3, 4.2, 3.4, body_col)
        fill_ellipse(px, w, h, cx + flip * 9, cy - 8, 4.2, 4.2, OUTLINE)
        fill_ellipse(px, w, h, cx + flip * 9, cy - 8, 3.2, 3.2, SIL_MID)
        fill_ellipse(px, w, h, cx + flip * 4, cy - 6, 4.5, 2.4, OUTLINE)
        for dx in range(-8, 11, 2):
            put(px, w, h, cx + dx, cy - 4 if dx < 4 else cy - 11, rim_col)
    else:
        fill_ellipse(px, w, h, cx, cy + 1, 11, 3.8, OUTLINE)
        fill_ellipse(px, w, h, cx, cy + 1, 9.5, 2.8, body_col)
        fill_ellipse(px, w, h, cx + flip * 9, cy - 1, 3.2, 3.0, OUTLINE)
        fill_ellipse(px, w, h, cx + flip * 9, cy - 1, 2.2, 2.0, SIL_MID)
        put(px, w, h, cx + flip * 8, cy - 3, rim_col)
        put(px, w, h, cx, cy - 2, rim_col)


def generate_start_ground(out_path, scale=4):
    w, h = 320, 180
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(555)

    for x in range(w):
        horizon = 136 + int(math.sin(x * 0.028) * 3 + math.cos(x * 0.07) * 2)
        for y in range(horizon, h):
            t = (y - horizon) / max(1, h - horizon)
            bayer = BAYER_4X4[y % 4][x % 4] / 16.0
            if t < 0.20 + bayer * 0.12:
                col = GRASS_LIGHT
            elif t < 0.58 + bayer * 0.14:
                col = GRASS_MID
            else:
                col = GRASS_DARK
            px[x, y] = col

    for sx, sy, srx, sry in ((160, 156, 44, 8), (86, 150, 22, 5), (238, 152, 26, 6)):
        fill_ellipse(px, w, h, sx, sy, srx, sry, (10, 14, 14, 255))

    draw_fallen_person(px, w, h, 88, 150, flip=1, is_lady=True)
    draw_fallen_person(px, w, h, 40, 146, flip=1, is_lady=False)
    draw_fallen_person(px, w, h, 224, 148, flip=-1, is_lady=False)
    draw_fallen_person(px, w, h, 272, 152, flip=-1, is_lady=False)
    draw_fallen_person(px, w, h, 118, 142, flip=-1, is_lady=False)

    for gx in range(2, w - 2, 3):
        base_y = rng.randint(146, h - 1)
        if 110 < gx < 210 and base_y > 152:
            continue
        gh = rng.randint(4, 11)
        lean = rng.choice([-2, -1, 1, 2])
        col = GRASS_RIM if base_y < 154 else GRASS_DARK
        for dy in range(gh):
            put(px, w, h, gx + int((dy / gh) * lean), base_y - dy, col)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_floating_hands(out_left, out_right, scale=4):
    """Separate floating ready fists (no forearms — normalized floating hands)."""
    w, h = 42, 42
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 21, 20

    # Small floating leather wrist cuff at base (no arm)
    fill_ellipse(px, w, h, cx, cy + 12, 8.5, 4.0, OUTLINE)
    fill_ellipse(px, w, h, cx, cy + 12, 7.0, 2.8, WRIST_BAND)
    fill_rect(px, w, h, cx - 3, cy + 10, cx + 3, cy + 11, WRIST_HI)

    # Clenched floating fist
    fill_ellipse(px, w, h, cx, cy, 12.5, 11.0, SKIN_OUT)
    fill_ellipse(px, w, h, cx, cy, 10.8, 9.4, SKIN_DARK)
    fill_ellipse(px, w, h, cx + 1, cy - 1, 9.2, 7.8, SKIN_MID)
    fill_ellipse(px, w, h, cx + 2, cy - 4, 6.4, 3.8, SKIN_LIGHT)

    # Four curled knuckles
    for i in range(4):
        kx = cx - 6 + i * 4.2
        ky = cy - 7 + (1 if i in (0, 3) else 0)
        fill_ellipse(px, w, h, kx, ky, 3.2, 2.8, SKIN_OUT)
        fill_ellipse(px, w, h, kx, ky, 2.2, 1.8, SKIN_MID)
        put(px, w, h, kx, ky - 1, SKIN_LIGHT)

    # Thumb braced on inner side
    fill_ellipse(px, w, h, cx + 9, cy + 1, 4.5, 5.2, SKIN_OUT)
    fill_ellipse(px, w, h, cx + 9, cy + 1, 3.2, 3.8, SKIN_MID)
    put(px, w, h, cx + 9, cy - 1, SKIN_LIGHT)

    left_scaled = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    left_scaled.save(out_left)
    left_scaled.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(out_right)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_forest_bg(os.path.join(ASSETS_DIR, "start_forest_bg.png"))
    generate_boss_body(os.path.join(ASSETS_DIR, "boss_joulupukki_body.png"))
    generate_boss_head(os.path.join(ASSETS_DIR, "boss_joulupukki_head.png"))
    generate_boss_claws(
        os.path.join(ASSETS_DIR, "boss_joulupukki_claw_l.png"),
        os.path.join(ASSETS_DIR, "boss_joulupukki_claw_r.png"),
    )
    generate_start_ground(os.path.join(ASSETS_DIR, "start_ground.png"))
    generate_floating_hands(
        os.path.join(ASSETS_DIR, "start_hand_l.png"),
        os.path.join(ASSETS_DIR, "start_hand_r.png"),
    )
    print("Generated modular start screen & Joulupukki assets in assets/")