"""Procedural dark-fantasy pixel-art & horror audio forge for Day 3's The Merged elite.

Generates:
  - assets/girl_vessel_sheet.png & .json       (run, tremble, engulf)
  - assets/merged_elite_sheet.png & .json      (idle, stalk, telegraph_light, telegraph_heavy, hit, stagger, death)
  - assets/merged_arm_heavy.png                (elongated green-reddish fourth-wall screen-grab arm)
  - assets/merged_swipe_light.png              (foreshortened green-reddish claw lunge toward the glass)
  - assets/screen_crack_overlay.png            (pixel-art cracked glass + emerald-crimson ooze streaks)
  - assets/audio/merged_*.wav                  (emerge, grab, slash, block, defy)
"""

import array
import json
import math
import os
import random
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
AUDIO_DIR = os.path.join(ASSETS_DIR, "audio")
SAMPLE_RATE = 44100


class PixelGrid:
    """Lightweight RGBA pixel grid saved via pygame.Surface (zero Pillow dependency)."""

    def __init__(self, w, h):
        self.w = int(w)
        self.h = int(h)
        self.size = (self.w, self.h)
        self.buf = [(0, 0, 0, 0)] * (self.w * self.h)

    def __getitem__(self, pos):
        x, y = pos
        return self.buf[y * self.w + x]

    def __setitem__(self, pos, col):
        x, y = pos
        self.buf[y * self.w + x] = col

    def load(self):
        return self

    def copy(self):
        c = PixelGrid(self.w, self.h)
        c.buf = list(self.buf)
        return c

    def paste(self, other, xy):
        ox, oy = xy
        for y in range(other.h):
            dy = oy + y
            if 0 <= dy < self.h:
                for x in range(other.w):
                    dx = ox + x
                    if 0 <= dx < self.w:
                        self.buf[dy * self.w + dx] = other.buf[y * other.w + x]

    def save_scaled(self, out_path, scale=1):
        pygame.init()
        surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        for y in range(self.h):
            row_off = y * self.w
            for x in range(self.w):
                col = self.buf[row_off + x]
                if col[3] > 0:
                    surf.set_at((x, y), col)
        if scale != 1:
            surf = pygame.transform.scale(surf, (self.w * scale, self.h * scale))
        pygame.image.save(surf, out_path)


BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]

# Shared dark-fantasy Fear & Hunger / Hands of Virtue palettes
INK = (10, 7, 10, 255)

SKIN_RAMP = [
    (68, 42, 44, 255),
    (124, 82, 74, 255),
    (176, 128, 108, 255),
    (216, 174, 146, 255),
    (242, 212, 186, 255),
]

DRESS_RAMP = [
    (42, 34, 42, 255),
    (82, 72, 76, 255),
    (132, 122, 116, 255),
    (184, 172, 158, 255),
    (224, 214, 198, 255),
]

HAIR_RAMP = [
    (18, 12, 18, 255),
    (40, 26, 30, 255),
    (68, 44, 42, 255),
    (102, 68, 58, 255),
]

# Signature green-reddish fused slime-flesh palettes for The Merged
SLIME_GREEN_RAMP = [
    (18, 52, 36, 255),
    (36, 98, 52, 255),
    (66, 156, 70, 255),
    (118, 210, 92, 255),
    (186, 246, 148, 255),
]

CRIMSON_FLESH_RAMP = [
    (32, 10, 16, 255),
    (76, 20, 28, 255),
    (132, 36, 42, 255),
    (184, 62, 58, 255),
    (226, 112, 92, 255),
]

# Blended sickly green-reddish ramp for elongated arms & fused tendrils
FUSED_ARM_GREEN_RED = [
    (24, 26, 20, 255),
    (52, 62, 34, 255),
    (96, 84, 42, 255),
    (138, 92, 48, 255),
    (120, 162, 68, 255),
    (194, 98, 76, 255),
    (212, 232, 134, 255),
]

HIT_RAMP = [
    (176, 132, 138, 255),
    (224, 186, 188, 255),
    (248, 234, 232, 255),
    (255, 255, 255, 255),
]


def hash2d(x, y):
    n = (x * 374761393 + y * 668265263) ^ (x * y * 1274126177)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def value_noise(x, y):
    ix, iy = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - ix, y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = hash2d(ix, iy)
    b = hash2d(ix + 1, iy)
    c = hash2d(ix, iy + 1)
    d = hash2d(ix + 1, iy + 1)
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy


def pick_dither(ramp, val, x, y, strength=0.18):
    v = max(0.0, min(0.999, val))
    thr = (BAYER_4X4[y & 3][x & 3] / 16.0 - 0.5) * strength
    idx = int(max(0.0, min(0.999, v + thr)) * len(ramp))
    return ramp[idx]


def apply_ink_outline(img, outline_col=INK):
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 180:
                        dst[x, y] = outline_col
                        break
    return out


def fill_ellipse(px, w, h, cx, cy, rx, ry, ramp, alpha=255, light=(-0.45, -0.65), vein_ramp=None, vein_bias=0.0):
    if rx <= 0.2 or ry <= 0.2:
        return
    x0 = max(0, int(math.floor(cx - rx - 1)))
    x1 = min(w - 1, int(math.ceil(cx + rx + 1)))
    y0 = max(0, int(math.floor(cy - ry - 1)))
    y1 = min(h - 1, int(math.ceil(cy + ry + 1)))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d2 = dx * dx + dy * dy
            if d2 <= 1.0:
                nz = math.sqrt(max(0.0, 1.0 - d2))
                ndotl = max(0.0, dx * light[0] + dy * light[1] + nz * 0.58)
                lum = 0.16 + ndotl * 0.78
                use_ramp = ramp
                if vein_ramp is not None:
                    vn = value_noise(x * 0.28, y * 0.28)
                    if vn < vein_bias:
                        use_ramp = vein_ramp
                col = pick_dither(use_ramp, lum, x, y)
                px[x, y] = (col[0], col[1], col[2], alpha)


def draw_capsule(px, w, h, x0, y0, x1, y1, r0, r1, ramp, vein_ramp=None, vein_freq=0.22, vein_thresh=0.44, alpha=255):
    steps = max(4, int(math.hypot(x1 - x0, y1 - y0) * 1.8))
    for i in range(steps + 1):
        t = i / float(steps)
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t
        r = r0 + (r1 - r0) * t
        ri = int(math.ceil(r + 1))
        for y in range(max(0, int(cy - ri)), min(h, int(cy + ri + 1))):
            for x in range(max(0, int(cx - ri)), min(w, int(cx + ri + 1))):
                dx = (x - cx) / max(0.5, r)
                dy = (y - cy) / max(0.5, r)
                d2 = dx * dx + dy * dy
                if d2 <= 1.0:
                    nz = math.sqrt(max(0.0, 1.0 - d2))
                    ndotl = max(0.0, -dx * 0.42 - dy * 0.62 + nz * 0.60)
                    lum = 0.15 + ndotl * 0.80
                    use_ramp = ramp
                    if vein_ramp is not None:
                        v = value_noise(x * vein_freq + t * 2.1, y * vein_freq)
                        if v < vein_thresh:
                            use_ramp = vein_ramp
                            lum = min(0.95, lum + 0.08)
                    col = pick_dither(use_ramp, lum, x, y)
                    px[x, y] = (col[0], col[1], col[2], alpha)


# ---------------------------------------------------------------------------
# 1. Little Girl Vessel Sprite Sheet (32x36 base -> 96x108 at 3x)
# ---------------------------------------------------------------------------

def draw_girl_frame(state, f, total_frames):
    w, h = 32, 36
    img = PixelGrid(w, h)
    px = img.load()
    t = f / float(total_frames)
    phase = t * math.tau

    cx = 16.0
    bob = 0.0
    shiver_x = 0.0
    lean = 0.0
    stride = 0.0
    engulf_t = 0.0

    if state == "run":
        bob = -abs(math.sin(phase)) * 2.4
        stride = math.sin(phase) * 3.8
        lean = 1.2
    elif state == "tremble":
        shiver_x = (-1.0 if f % 2 == 0 else 1.0) * 1.15
        bob = 0.8 + abs(math.sin(phase * 2.0)) * 0.6
        lean = 0.4
    elif state == "engulf":
        engulf_t = t
        shiver_x = math.sin(phase * 3.0) * (1.2 + engulf_t * 1.4)
        bob = -math.sin(t * math.pi) * 1.5

    gx = cx + shiver_x
    gy = 29.0 + bob

    # Ground shadow
    sh_rx = 6.5 + engulf_t * 4.0
    for y in range(29, 35):
        for x in range(4, 28):
            if ((x - cx) / sh_rx) ** 2 + ((y - 31.8) / 2.2) ** 2 <= 1.0:
                px[x, y] = (14, 24, 18, 110)

    # Legs / feet
    l_leg_x = gx - 2.1 - stride * 0.6
    r_leg_x = gx + 2.1 + stride * 0.6
    leg_y = gy + 0.5
    draw_capsule(px, w, h, gx - 1.6, gy - 4.0, l_leg_x, min(32.0, leg_y + 1.5), 1.4, 1.2, SKIN_RAMP)
    draw_capsule(px, w, h, gx + 1.6, gy - 4.0, r_leg_x, min(32.0, leg_y + 1.5), 1.4, 1.2, SKIN_RAMP)

    # Tattered medieval linen dress skirt & torso
    dress_w = 5.4 + engulf_t * 3.0
    dress_h = 8.4 + engulf_t * 1.8
    dress_cy = gy - 8.2
    dress_vein = SLIME_GREEN_RAMP if engulf_t > 0.25 else None
    fill_ellipse(
        px, w, h, gx + lean * 0.3, dress_cy + 1.5, dress_w, dress_h * 0.68,
        DRESS_RAMP, vein_ramp=dress_vein, vein_bias=engulf_t * 0.72,
    )
    fill_ellipse(
        px, w, h, gx + lean * 0.6, dress_cy - 3.2, 3.8 + engulf_t * 2.0, 4.4,
        DRESS_RAMP, vein_ramp=CRIMSON_FLESH_RAMP if engulf_t > 0.45 else None,
        vein_bias=max(0.0, (engulf_t - 0.3) * 0.8),
    )

    # Arms
    if state == "run":
        draw_capsule(px, w, h, gx - 3.2, dress_cy - 4.5, gx - 5.5 + stride * 0.5, dress_cy - 0.5, 1.3, 1.1, SKIN_RAMP)
        draw_capsule(px, w, h, gx + 3.2, dress_cy - 4.5, gx + 5.8 - stride * 0.5, dress_cy - 1.2, 1.3, 1.1, SKIN_RAMP)
    elif state == "tremble":
        # Clutching chest / shivering hands
        draw_capsule(px, w, h, gx - 3.4, dress_cy - 4.2, gx - 1.2, dress_cy - 1.6, 1.3, 1.1, SKIN_RAMP)
        draw_capsule(px, w, h, gx + 3.4, dress_cy - 4.2, gx + 1.2, dress_cy - 1.6, 1.3, 1.1, SKIN_RAMP)
    else:
        # Flailing as slimes surge into her sleeves & mouth
        flail = math.sin(phase * 2.0) * 2.5
        arm_ramp = FUSED_ARM_GREEN_RED if engulf_t > 0.55 else SKIN_RAMP
        draw_capsule(px, w, h, gx - 3.6, dress_cy - 4.2, gx - 7.5 - engulf_t * 3.0, dress_cy - 6.0 + flail, 1.5, 1.3, arm_ramp)
        draw_capsule(px, w, h, gx + 3.6, dress_cy - 4.2, gx + 7.5 + engulf_t * 3.0, dress_cy - 5.5 - flail, 1.5, 1.3, arm_ramp)

    # Head + dark braided hair
    head_x = gx + lean
    head_y = dress_cy - 9.8 + (1.0 if state == "tremble" else 0.0)
    fill_ellipse(px, w, h, head_x, head_y - 0.4, 4.9, 5.2, HAIR_RAMP)
    # Trailing braid
    draw_capsule(px, w, h, head_x - 3.6, head_y + 1.2, head_x - 5.4 - lean * 0.7, head_y + 6.4, 1.7, 1.1, HAIR_RAMP)
    # Face
    fill_ellipse(
        px, w, h, head_x + 0.4, head_y + 0.5, 3.8, 3.9, SKIN_RAMP,
        vein_ramp=SLIME_GREEN_RAMP if engulf_t > 0.5 else None,
        vein_bias=max(0.0, (engulf_t - 0.45) * 0.9),
    )
    # Hair bangs
    fill_ellipse(px, w, h, head_x, head_y - 2.6, 4.5, 2.2, HAIR_RAMP)

    # Engulfing slime-crimson globs forcing into eyes, mouth, torso, limbs
    if state == "engulf":
        for i in range(6):
            ang = (i / 6.0) * math.tau + engulf_t * 2.2
            dist = max(0.0, (1.0 - engulf_t) * 10.5)
            bx = gx + math.cos(ang) * dist
            by = (dress_cy - 2.0) + math.sin(ang) * (dist * 0.75)
            br = 2.4 + engulf_t * 2.4
            ramp = SLIME_GREEN_RAMP if i % 2 == 0 else CRIMSON_FLESH_RAMP
            fill_ellipse(px, w, h, bx, by, br, br * 0.85, ramp)

    img = apply_ink_outline(img)
    px = img.load()

    # Terrified eyes & gasping mouth (drawn after outline for razor clarity)
    ex1, ex2 = int(round(head_x - 0.8)), int(round(head_x + 2.2))
    ey = int(round(head_y + 0.3))
    for ex in (ex1, ex2):
        if 1 <= ex < w - 1 and 1 <= ey < h - 1:
            if state == "engulf" and engulf_t > 0.55:
                px[ex, ey] = (232, 250, 146, 255)
                px[ex, ey + 1] = (182, 46, 48, 255)
            else:
                px[ex, ey] = (250, 248, 240, 255)
                px[ex, ey + 1] = (18, 12, 18, 255)
    # Mouth (open gasp / slime pouring in)
    mx, my = int(round(head_x + 0.8)), int(round(head_y + 2.6))
    if 1 <= mx < w - 1 and 1 <= my < h - 1:
        if state == "engulf" and engulf_t > 0.25:
            px[mx, my] = (92, 206, 84, 255)
            px[mx, my + 1] = (166, 42, 48, 255)
        elif state == "tremble":
            px[mx, my] = (46, 18, 24, 255)

    return img


# ---------------------------------------------------------------------------
# 2. THE MERGED Elite Sprite Sheet (48x52 base -> 144x156 at 3x)
# ---------------------------------------------------------------------------

def draw_merged_frame(state, f, total_frames):
    w, h = 48, 52
    img = PixelGrid(w, h)
    px = img.load()
    t = f / float(total_frames)
    phase = t * math.tau

    cx = 24.0
    base_y = 44.0
    bob = 0.0
    hunch = 0.0
    arm_spread = 0.0
    arm_reach = 0.0
    alpha = 255
    body_ramp = SLIME_GREEN_RAMP
    vein_ramp = CRIMSON_FLESH_RAMP
    dress_ramp = DRESS_RAMP
    skin_ramp = SKIN_RAMP
    eye_col = (248, 242, 166, 255)

    if state == "idle":
        bob = math.sin(phase) * 1.4
        hunch = math.sin(phase) * 0.8
    elif state == "stalk":
        bob = -abs(math.sin(phase)) * 2.5
        hunch = 2.0 + math.sin(phase) * 1.2
        arm_spread = math.sin(phase) * 2.8
    elif state == "telegraph_light":
        # Coiling right arm forward with glowing crimson-green fury
        bob = -1.5 + math.sin(phase * 2.0) * 1.0
        hunch = 3.2
        arm_reach = t * 8.5
        eye_col = (255, 118, 92, 255)
    elif state == "telegraph_heavy":
        # Convulsing wide, stretching BOTH long green-reddish arms outward toward the viewer!
        bob = -2.2 + (-1.0 if f % 2 == 0 else 1.0) * 1.1
        hunch = -1.2
        arm_spread = 5.5 + t * 8.0
        arm_reach = t * 5.0
        eye_col = (214, 255, 128, 255)
    elif state == "hit":
        hunch = -3.0 * math.sin(t * math.pi)
        bob = 1.2 * math.sin(t * math.pi)
        if f in (0, 1):
            body_ramp = HIT_RAMP
            vein_ramp = HIT_RAMP
            dress_ramp = HIT_RAMP
            skin_ramp = HIT_RAMP
    elif state == "stagger":
        # Kneeling / hunched open and vulnerable
        bob = 4.6 + math.sin(phase * 2.0) * 0.9
        hunch = 3.4
        arm_spread = -2.0
        eye_col = (180, 152, 118, 255)
    elif state == "death":
        bob = t * 11.0
        arm_spread = t * 6.0
        alpha = int(255 * max(0.0, 1.0 - max(0.0, (t - 0.35) / 0.65)))

    cy = base_y + bob

    # Ground dark slime-blood puddle shadow
    if alpha > 35:
        sh_rx = 14.0 + (t * 6.0 if state == "death" else math.sin(phase) * 1.2)
        for y in range(41, 50):
            for x in range(4, 44):
                d2 = ((x - cx) / sh_rx) ** 2 + ((y - 45.8) / 3.4) ** 2
                if d2 <= 1.0:
                    col = (24, 48, 30) if ((x + y) % 3 != 0) else (64, 20, 26)
                    px[x, y] = (*col, int(135 * (alpha / 255.0)))

    # Crooked legs / trailing slime tendrils
    stride = math.sin(phase) * 3.5 if state == "stalk" else 0.0
    draw_capsule(px, w, h, cx - 4.2, cy - 11.0, cx - 5.2 - stride, min(46.0, cy + 0.8), 2.6, 1.9, body_ramp, vein_ramp, alpha=alpha)
    draw_capsule(px, w, h, cx + 4.2, cy - 11.0, cx + 5.2 + stride, min(46.0, cy + 0.8), 2.6, 1.9, body_ramp, vein_ramp, alpha=alpha)

    # Bloated slime-pulsing lower dress & vessel torso
    torso_y = cy - 17.5
    fill_ellipse(
        px, w, h, cx + hunch * 0.25, torso_y + 4.5, 9.6, 9.2,
        dress_ramp, alpha=alpha, vein_ramp=body_ramp, vein_bias=0.52,
    )
    # Swollen bursting green-crimson slime core inside her chest/belly
    fill_ellipse(
        px, w, h, cx + hunch * 0.4, torso_y - 1.5, 8.8, 8.4,
        body_ramp, alpha=alpha, vein_ramp=vein_ramp, vein_bias=0.45,
    )
    # Torn linen shreds clinging across shoulders
    fill_ellipse(
        px, w, h, cx + hunch * 0.45, torso_y - 6.8, 7.2, 3.6,
        dress_ramp, alpha=alpha, vein_ramp=vein_ramp, vein_bias=0.35,
    )

    # Elongated monstrous green-reddish arms!
    l_shoulder = (cx - 7.5, torso_y - 5.2)
    r_shoulder = (cx + 7.5, torso_y - 5.2)
    if state == "telegraph_heavy":
        l_elbow = (l_shoulder[0] - 6.0 - arm_spread * 0.45, l_shoulder[1] - 3.0)
        l_hand = (max(3.0, l_shoulder[0] - 12.0 - arm_spread * 0.7), l_shoulder[1] + 5.0 - arm_reach * 0.6)
        r_elbow = (r_shoulder[0] + 6.0 + arm_spread * 0.45, r_shoulder[1] - 3.0)
        r_hand = (min(w - 4.0, r_shoulder[0] + 12.0 + arm_spread * 0.7), r_shoulder[1] + 5.0 - arm_reach * 0.6)
    elif state == "telegraph_light":
        l_elbow = (l_shoulder[0] - 4.5, l_shoulder[1] + 5.5)
        l_hand = (l_shoulder[0] - 7.5, l_shoulder[1] + 13.0)
        # Right claw cocked high & swollen forward toward camera
        r_elbow = (r_shoulder[0] + 6.5, r_shoulder[1] - 4.5)
        r_hand = (min(w - 4.0, r_shoulder[0] + 9.5 + arm_reach * 0.4), r_shoulder[1] - 9.0 + arm_reach * 0.3)
    else:
        sway = math.sin(phase) * 2.2
        l_elbow = (l_shoulder[0] - 5.5 - arm_spread * 0.3, l_shoulder[1] + 6.0 + sway)
        l_hand = (max(4.0, l_shoulder[0] - 8.5 - arm_spread * 0.45), min(46.0, l_shoulder[1] + 16.5 + sway))
        r_elbow = (r_shoulder[0] + 5.5 + arm_spread * 0.3, r_shoulder[1] + 6.0 - sway)
        r_hand = (min(w - 5.0, r_shoulder[0] + 8.5 + arm_spread * 0.45), min(46.0, r_shoulder[1] + 16.5 - sway))

    for sh, el, ha, r_tip in ((l_shoulder, l_elbow, l_hand, 2.8), (r_shoulder, r_elbow, r_hand, 3.2 if state == "telegraph_light" else 2.8)):
        draw_capsule(px, w, h, sh[0], sh[1], el[0], el[1], 3.0, 2.5, body_ramp, vein_ramp, vein_thresh=0.46, alpha=alpha)
        draw_capsule(px, w, h, el[0], el[1], ha[0], ha[1], 2.5, r_tip, vein_ramp, body_ramp, vein_thresh=0.48, alpha=alpha)
        # Three splayed claws at fingertips
        for ci in (-1, 0, 1):
            ang = math.atan2(ha[1] - el[1], ha[0] - el[0]) + ci * 0.48
            tx = ha[0] + math.cos(ang) * (4.2 if state.startswith("telegraph") else 3.0)
            ty = ha[1] + math.sin(ang) * (4.2 if state.startswith("telegraph") else 3.0)
            draw_capsule(px, w, h, ha[0], ha[1], tx, ty, 1.1, 0.6, vein_ramp, body_ramp, alpha=alpha)

    # Tilted vessel head with matted hair, half-consumed pale face, and slime-red crown bulges
    head_x = cx + hunch * 0.9
    head_y = torso_y - 13.8 + (2.5 if state == "stagger" else 0.0)
    fill_ellipse(px, w, h, head_x, head_y - 0.8, 6.4, 6.8, HAIR_RAMP, alpha=alpha)
    # Slime sacs bursting out from the side of the head/neck
    fill_ellipse(px, w, h, head_x - 5.0, head_y - 2.2, 3.4, 3.0, body_ramp, alpha=alpha, vein_ramp=vein_ramp, vein_bias=0.35)
    fill_ellipse(px, w, h, head_x + 4.8, head_y + 1.4, 3.0, 2.8, vein_ramp, alpha=alpha, vein_ramp=body_ramp, vein_bias=0.35)
    # Pale vessel face
    fill_ellipse(px, w, h, head_x + 0.5, head_y + 0.8, 4.7, 4.8, skin_ramp, alpha=alpha, vein_ramp=body_ramp, vein_bias=0.36)
    # Hanging hair strands
    fill_ellipse(px, w, h, head_x - 0.3, head_y - 3.6, 5.8, 2.7, HAIR_RAMP, alpha=alpha)
    draw_capsule(px, w, h, head_x - 5.2, head_y + 1.0, head_x - 6.8, head_y + 9.2, 2.0, 1.2, HAIR_RAMP, alpha=alpha)
    draw_capsule(px, w, h, head_x + 5.2, head_y + 1.0, head_x + 6.4, head_y + 8.4, 1.8, 1.1, HAIR_RAMP, alpha=alpha)

    # Dripping slime-blood globules
    if alpha > 50 and state != "death":
        for i in range(3):
            drip_p = (t + i * 0.33) % 1.0
            dx = int(cx + (-6 + i * 6))
            dy = int(torso_y + 4 + drip_p * 12)
            if 2 <= dx < w - 2 and 2 <= dy < h - 2:
                dcol = SLIME_GREEN_RAMP[3] if i % 2 == 0 else CRIMSON_FLESH_RAMP[3]
                px[dx, dy] = (dcol[0], dcol[1], dcol[2], alpha)

    if alpha > 35:
        img = apply_ink_outline(img)
        px = img.load()

    # Glowing hollow eyes & split slime-bleeding jaw
    if alpha > 60:
        for ox in (-1.6, 2.2):
            ex = int(round(head_x + ox))
            ey = int(round(head_y + 0.8))
            if 2 <= ex < w - 2 and 2 <= ey < h - 2:
                px[ex - 1, ey] = (18, 10, 16, alpha)
                px[ex + 1, ey] = (18, 10, 16, alpha)
                px[ex, ey - 1] = (18, 10, 16, alpha)
                px[ex, ey + 1] = (18, 10, 16, alpha)
                px[ex, ey] = (eye_col[0], eye_col[1], eye_col[2], alpha)
        # Wide gaping jaw with emerald-red ooze
        mx, my = int(round(head_x + 0.4)), int(round(head_y + 3.6))
        for ox in (-1, 0, 1):
            if 1 <= mx + ox < w - 1 and 1 <= my + 1 < h - 1:
                px[mx + ox, my] = (24, 10, 14, alpha)
                px[mx + ox, my + 1] = (164, 42, 48, alpha) if ox == 0 else (84, 188, 76, alpha)

    return img


# ---------------------------------------------------------------------------
# 3. Fourth-Wall Heavy Screen-Grab Arm (168x76 base * 3 -> 504x228)
# ---------------------------------------------------------------------------

def forge_heavy_arm(out_path, scale=3):
    w, h = 168, 76
    img = PixelGrid(w, h)
    px = img.load()

    # Arm extends from left edge (x=0) reaching inward to clawed palm around x=128..162
    # Sinusoidal sinewy forearm made of fused sickly green slime & raw crimson flesh cords
    points = []
    for i in range(42):
        t = i / 41.0
        ax = t * 124.0
        ay = 39.0 + math.sin(t * math.pi * 1.4) * 6.5 - t * 3.0
        r = 14.5 - t * 4.0 + math.sin(t * 16.0) * 1.6
        points.append((ax, ay, r))

    for i in range(len(points) - 1):
        x0, y0, r0 = points[i]
        x1, y1, r1 = points[i + 1]
        draw_capsule(
            px, w, h, x0, y0, x1, y1, r0, r1,
            SLIME_GREEN_RAMP, vein_ramp=CRIMSON_FLESH_RAMP,
            vein_freq=0.16, vein_thresh=0.47,
        )

    # Thick exposed crimson muscle-vein rope twisting along the length of the arm
    for i in range(36):
        t = i / 35.0
        vx = t * 126.0
        vy = 39.0 + math.sin(t * math.pi * 1.4) * 6.5 - t * 3.0 + math.sin(t * 12.0) * 6.0
        vr = 3.2 - t * 0.8
        fill_ellipse(px, w, h, vx, vy, vr, vr * 0.85, CRIMSON_FLESH_RAMP)

    # Bulging slime pustules & hanging ooze drips beneath the arm
    for bx, by, br, is_red in (
        (24, 49, 5.2, False),
        (52, 27, 4.4, True),
        (78, 50, 5.6, False),
        (104, 29, 4.0, True),
    ):
        fill_ellipse(px, w, h, bx, by, br, br * 0.85, CRIMSON_FLESH_RAMP if is_red else SLIME_GREEN_RAMP)
        # Hanging drip strand
        draw_capsule(px, w, h, bx, by + br * 0.5, bx + 1.5, min(h - 4, by + br + 11.0), 1.8, 0.8, SLIME_GREEN_RAMP if not is_red else CRIMSON_FLESH_RAMP)

    # Swollen clawed palm pressing straight into the screen glass (x=122..144)
    palm_x, palm_y = 128.0, 37.0
    fill_ellipse(px, w, h, palm_x, palm_y, 13.5, 14.0, SLIME_GREEN_RAMP, vein_ramp=CRIMSON_FLESH_RAMP, vein_bias=0.50)

    # Five elongated, crooked, grabbing fingers splayed wide against the screen!
    fingers = [
        # (knuckle_off_y, mid_x, mid_y, tip_x, tip_y, base_r)
        (-11.0, 142.0, 14.0, 158.0, 8.0, 3.4),   # Thumb / top claw
        (-6.0,  147.0, 22.0, 163.0, 19.0, 3.6),  # Index
        (0.0,   149.0, 35.0, 164.0, 36.0, 3.8),  # Middle
        (6.5,   146.0, 49.0, 161.0, 53.0, 3.5),  # Ring
        (11.5,  140.0, 60.0, 152.0, 66.0, 3.0),  # Pinky
    ]
    for ky, mx, my, tx, ty, br in fingers:
        kx = palm_x + 7.0
        ky_abs = palm_y + ky
        draw_capsule(px, w, h, kx, ky_abs, mx, my, br, br * 0.82, SLIME_GREEN_RAMP, vein_ramp=CRIMSON_FLESH_RAMP, vein_thresh=0.52)
        draw_capsule(px, w, h, mx, my, tx, ty, br * 0.82, br * 0.52, CRIMSON_FLESH_RAMP, vein_ramp=SLIME_GREEN_RAMP, vein_thresh=0.40)
        # Sharp pale-crimson claw tip pressing into glass
        fill_ellipse(px, w, h, tx + 1.0, ty, 2.2, 1.8, HIT_RAMP)

    img = apply_ink_outline(img)
    img.save_scaled(out_path, scale=scale)


# ---------------------------------------------------------------------------
# 4. Fourth-Wall Light Attack Claw Lunge (96x96 base * 3 -> 288x288)
# ---------------------------------------------------------------------------

def forge_light_swipe(out_path, scale=3):
    w, h = 96, 96
    img = PixelGrid(w, h)
    px = img.load()

    # Three vicious diagonal green-reddish slime-claw slash arcs lunging into the viewer's glass
    slash_specs = [
        ((14, 16), (48, 40), (82, 74), 6.2),
        ((26, 10), (58, 36), (86, 60), 5.0),
        ((10, 32), (38, 56), (72, 84), 4.8),
    ]
    for (x0, y0), (xm, ym), (x1, y1), max_r in slash_specs:
        steps = 44
        for i in range(steps + 1):
            t = i / float(steps)
            u = 1.0 - t
            cx = u * u * x0 + 2 * u * t * xm + t * t * x1
            cy = u * u * y0 + 2 * u * t * ym + t * t * y1
            r = max(1.0, math.sin(t * math.pi) * max_r)
            ri = int(math.ceil(r + 1))
            for y in range(max(0, int(cy - ri)), min(h, int(cy + ri + 1))):
                for x in range(max(0, int(cx - ri)), min(w, int(cx + ri + 1))):
                    d2 = ((x - cx) / r) ** 2 + ((y - cy) / r) ** 2
                    if d2 <= 1.0:
                        core = 1.0 - math.sqrt(d2)
                        use_ramp = CRIMSON_FLESH_RAMP if (value_noise(x * 0.2, y * 0.2) < 0.52) else SLIME_GREEN_RAMP
                        if core > 0.65:
                            col = (242, 250, 188, 255)
                        else:
                            col = pick_dither(use_ramp, 0.35 + core * 0.62, x, y)
                        px[x, y] = col

    # Splatter droplets flying off the claw tips
    rng = random.Random(303)
    for _ in range(28):
        sx = rng.randint(12, 84)
        sy = rng.randint(12, 84)
        sr = rng.uniform(1.2, 2.8)
        ramp = SLIME_GREEN_RAMP if rng.random() < 0.55 else CRIMSON_FLESH_RAMP
        fill_ellipse(px, w, h, sx, sy, sr, sr, ramp)

    img = apply_ink_outline(img)
    img.save_scaled(out_path, scale=scale)


# ---------------------------------------------------------------------------
# 5. Fourth-Wall Cracked Screen Overlay (320x180 base * 4 -> 1280x720)
# ---------------------------------------------------------------------------

def forge_screen_crack(out_path, scale=4):
    w, h = 320, 180
    img = PixelGrid(w, h)
    px = img.load()
    rng = random.Random(777)

    # Two impact fracture hubs (left-center & right-center where arms grip the glass)
    hubs = [(86, 86), (234, 92)]
    for hx, hy in hubs:
        # Spiderweb cracks radiating outward
        rays = 11
        for r_i in range(rays):
            ang = (r_i / float(rays)) * math.tau + rng.uniform(-0.18, 0.18)
            length = rng.uniform(34.0, 96.0)
            cx, cy = float(hx), float(hy)
            for step in range(int(length)):
                if step % 9 == 0:
                    ang += rng.uniform(-0.24, 0.24)
                cx += math.cos(ang)
                cy += math.sin(ang)
                ix, iy = int(round(cx)), int(round(cy))
                if 0 <= ix < w and 0 <= iy < h:
                    fade = max(0.0, 1.0 - step / length)
                    a = int(215 * fade)
                    px[ix, iy] = (14, 10, 16, a)
                    if ix + 1 < w:
                        px[ix + 1, iy] = (232, 244, 224, int(150 * fade))
                # Branch fracture
                if step in (18, 38) and rng.random() < 0.65:
                    bang = ang + rng.choice([-0.55, 0.55])
                    bx, by = cx, cy
                    for bstep in range(18):
                        bx += math.cos(bang)
                        by += math.sin(bang)
                        bix, biy = int(round(bx)), int(round(by))
                        if 0 <= bix < w and 0 <= biy < h:
                            bf = (1.0 - bstep / 18.0) * fade
                            px[bix, biy] = (22, 16, 22, int(175 * bf))

        # Concentric glass shatter ring around impact point
        for rad in (10, 22):
            for deg in range(0, 360, 4):
                a_rad = math.radians(deg)
                jx = int(round(hx + math.cos(a_rad) * (rad + rng.uniform(-1.2, 1.2))))
                jy = int(round(hy + math.sin(a_rad) * (rad + rng.uniform(-1.2, 1.2))))
                if 0 <= jx < w and 0 <= jy < h:
                    px[jx, jy] = (236, 246, 232, 140)

    # Dripping emerald-crimson ooze streaks along the edges of the fourth-wall glass
    for i in range(26):
        edge_left = i % 2 == 0
        sx = rng.randint(2, 48) if edge_left else rng.randint(w - 50, w - 3)
        sy = rng.randint(6, h - 42)
        drip_len = rng.randint(12, 34)
        is_red = rng.random() < 0.45
        col = (148, 36, 44) if is_red else (64, 158, 72)
        hi = (212, 96, 86) if is_red else (142, 226, 114)
        for dy in range(drip_len):
            yy = sy + dy
            if 0 <= yy < h:
                fade = 1.0 - (dy / float(drip_len)) * 0.6
                a = int(165 * fade)
                px[sx, yy] = (*col, a)
                if sx + 1 < w and dy < drip_len - 4:
                    px[sx + 1, yy] = (*hi, int(110 * fade))

    img.save_scaled(out_path, scale=scale)


# ---------------------------------------------------------------------------
# 6. Procedural Horror & Parry WAV Audio Forge
# ---------------------------------------------------------------------------

def _write_wav(path, samples):
    peak = max((abs(s) for s in samples), default=1.0)
    gain = 0.86 / max(1e-6, peak)
    pcm = array.array("h", [max(-32767, min(32767, int(s * gain * 32767))) for s in samples])
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def forge_merged_audio():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    rng = random.Random(333)

    # 1. merged_emerge.wav — wet grotesque tear + deep horror brass/sub swell (0.95s)
    n = int(SAMPLE_RATE * 0.95)
    out = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = min(1.0, t / 0.04) * math.exp(-t * 2.1)
        sub_f = 92.0 - 42.0 * min(1.0, t / 0.7)
        sub = math.sin(math.tau * sub_f * t) * 0.65 + math.sin(math.tau * (sub_f * 1.498) * t) * 0.35
        squelch = math.sin(math.tau * (260.0 + 180.0 * math.sin(t * 24.0)) * t) * 0.35 * math.exp(-t * 4.0)
        noise = rng.uniform(-1.0, 1.0)
        lp += 0.14 * (noise - lp)
        out[i] = math.tanh((sub + squelch + lp * 0.85) * 1.4) * env
    _write_wav(os.path.join(AUDIO_DIR, "merged_emerge.wav"), out)

    # 2. merged_grab.wav — heavy fourth-wall glass slam + wet clamp (0.48s)
    n = int(SAMPLE_RATE * 0.48)
    out = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        thud = math.sin(math.tau * (135.0 * math.exp(-t * 9.0) + 38.0) * t) * math.exp(-t * 7.5)
        crack = (rng.uniform(-1.0, 1.0) * math.exp(-t * 22.0)) * 0.9
        ring = (math.sin(math.tau * 2180.0 * t) + math.sin(math.tau * 3310.0 * t) * 0.6) * math.exp(-t * 14.0) * 0.35
        lp += 0.25 * (crack - lp)
        out[i] = math.tanh((thud * 1.1 + crack * 0.55 + lp * 0.6 + ring) * 1.3)
    _write_wav(os.path.join(AUDIO_DIR, "merged_grab.wav"), out)

    # 3. merged_slash.wav — fast green-red slime-claw whip across the glass (0.32s)
    n = int(SAMPLE_RATE * 0.32)
    out = [0.0] * n
    prev = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = math.sin(min(1.0, t / 0.05) * math.pi * 0.5) * math.exp(-t * 9.5)
        whip = math.sin(math.tau * (620.0 - 460.0 * (t / 0.32)) * t) * 0.55
        n_raw = rng.uniform(-1.0, 1.0)
        hp = n_raw - prev * 0.82
        prev = n_raw
        out[i] = math.tanh((whip + hp * 0.7) * 1.35) * env
    _write_wav(os.path.join(AUDIO_DIR, "merged_slash.wav"), out)

    # 4. merged_block.wav — crisp metallic-bone parry clang! (0.36s)
    n = int(SAMPLE_RATE * 0.36)
    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = math.exp(-t * 11.0)
        s = (
            math.sin(math.tau * 587.3 * t) * 0.55
            + math.sin(math.tau * 1174.6 * t) * 0.42
            + math.sin(math.tau * 1760.0 * t) * 0.30
            + math.sin(math.tau * 2490.0 * t) * 0.22 * math.exp(-t * 16.0)
        )
        click = rng.uniform(-1.0, 1.0) * math.exp(-t * 65.0) * 0.65
        out[i] = math.tanh((s + click) * 1.2) * env
    _write_wav(os.path.join(AUDIO_DIR, "merged_block.wav"), out)

    # 5. merged_defy.wav — violent shatter & triumphant break-free burst (0.52s)
    n = int(SAMPLE_RATE * 0.52)
    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = math.exp(-t * 5.2)
        boom = math.sin(math.tau * (160.0 * math.exp(-t * 7.0) + 52.0) * t) * 0.75
        chord = (
            math.sin(math.tau * 440.0 * t) * 0.35
            + math.sin(math.tau * 554.37 * t) * 0.28
            + math.sin(math.tau * 659.25 * t) * 0.30
        ) * min(1.0, t / 0.03)
        shatter = rng.uniform(-1.0, 1.0) * math.exp(-t * 16.0) * 0.65
        out[i] = math.tanh((boom + chord + shatter) * 1.25) * env
    _write_wav(os.path.join(AUDIO_DIR, "merged_defy.wav"), out)


def generate_all():
    os.makedirs(ASSETS_DIR, exist_ok=True)

    # 1. Girl Vessel sheet
    girl_states = [
        ("run", 6, 12, True),
        ("tremble", 6, 14, True),
        ("engulf", 8, 9, False),
    ]
    fw, fh, scale = 32, 36, 3
    max_cols = max(c for _, c, _, _ in girl_states)
    sheet = PixelGrid(fw * max_cols, fh * len(girl_states))
    anims = {}
    for row, (name, count, fps, loop) in enumerate(girl_states):
        for f in range(count):
            fr = draw_girl_frame(name, f, count)
            sheet.paste(fr, (f * fw, row * fh))
        anims[name] = {"row": row, "frames": count, "fps": fps, "loop": loop}
    sheet.save_scaled(os.path.join(ASSETS_DIR, "girl_vessel_sheet.png"), scale=scale)
    with open(os.path.join(ASSETS_DIR, "girl_vessel_sheet.json"), "w", encoding="utf-8") as fp:
        json.dump(
            {
                "image": "girl_vessel_sheet.png",
                "frame_width": fw * scale,
                "frame_height": fh * scale,
                "animations": anims,
            },
            fp,
            indent=2,
        )

    # 2. The Merged Elite sheet
    merged_states = [
        ("idle", 6, 8, True),
        ("stalk", 6, 10, True),
        ("telegraph_light", 6, 12, False),
        ("telegraph_heavy", 6, 12, False),
        ("hit", 4, 20, False),
        ("stagger", 6, 8, True),
        ("death", 8, 12, False),
    ]
    mfw, mfh, mscale = 48, 52, 3
    mcols = max(c for _, c, _, _ in merged_states)
    msheet = PixelGrid(mfw * mcols, mfh * len(merged_states))
    manims = {}
    for row, (name, count, fps, loop) in enumerate(merged_states):
        for f in range(count):
            fr = draw_merged_frame(name, f, count)
            msheet.paste(fr, (f * mfw, row * mfh))
        manims[name] = {"row": row, "frames": count, "fps": fps, "loop": loop}
    msheet.save_scaled(os.path.join(ASSETS_DIR, "merged_elite_sheet.png"), scale=mscale)
    with open(os.path.join(ASSETS_DIR, "merged_elite_sheet.json"), "w", encoding="utf-8") as fp:
        json.dump(
            {
                "image": "merged_elite_sheet.png",
                "frame_width": mfw * mscale,
                "frame_height": mfh * mscale,
                "animations": manims,
            },
            fp,
            indent=2,
        )

    # 3-5. Fourth-wall screen attack assets
    forge_heavy_arm(os.path.join(ASSETS_DIR, "merged_arm_heavy.png"), scale=3)
    forge_light_swipe(os.path.join(ASSETS_DIR, "merged_swipe_light.png"), scale=3)
    forge_screen_crack(os.path.join(ASSETS_DIR, "screen_crack_overlay.png"), scale=4)

    # 6. Audio WAVs
    forge_merged_audio()
    print("Forged all Day 3 Girl Vessel, The Merged Elite, Fourth-Wall Screen Attack sprites, and SFX.")


if __name__ == "__main__":
    generate_all()
