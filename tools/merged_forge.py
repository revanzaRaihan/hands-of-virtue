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
# Clean Medieval Peasant Palette (matched to lady_forge.py & slime_sheet.png)
# ---------------------------------------------------------------------------

LADY_OUTLINE = (28, 20, 18, 255)
SLIME_OUTLINE = (14, 40, 26, 255)

P_SKIN_HI  = (246, 218, 194, 255)
P_SKIN_MID = (228, 190, 162, 255)
P_SKIN_DK  = (194, 150, 124, 255)

P_HAIR_DK  = (62, 40, 28, 255)
P_HAIR_MID = (98, 66, 44, 255)
P_HAIR_HI  = (138, 98, 68, 255)

P_DRESS_HI  = (244, 236, 216, 255)
P_DRESS_MID = (216, 204, 178, 255)
P_DRESS_DK  = (172, 158, 132, 255)

P_BODICE_HI  = (124, 138, 162, 255)
P_BODICE_MID = (88, 102, 128, 255)
P_BODICE_DK  = (56, 68, 88, 255)

SL_DEEP = (22, 72, 48, 255)
SL_SHAD = (40, 120, 62, 255)
SL_BASE = (68, 174, 78, 255)
SL_LIT  = (118, 218, 96, 255)
SL_SPEC = (186, 248, 152, 255)


def _put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def _blend(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
        255,
    )


def _flat_ellipse(px, w, h, cx, cy, rx, ry, col):
    if rx <= 0.1 or ry <= 0.1:
        return
    for y in range(max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                px[x, y] = col


def _flat_rect(px, w, h, x0, y0, x1, y1, col):
    for y in range(max(0, int(round(y0))), min(h, int(round(y1)) + 1)):
        for x in range(max(0, int(round(x0))), min(w, int(round(x1)) + 1)):
            px[x, y] = col


def _flat_line(px, w, h, x0, y0, x1, y1, r, col):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2.0))
    for i in range(steps + 1):
        u = i / float(steps)
        _flat_ellipse(px, w, h, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, r, r, col)


def _draw_glossy_slime_blob(px, w, h, cx, cy, rx, ry, alpha=255, red_vein=0.0):
    """Draw a glossy slime blob matching sprite_forge.py shading."""
    if rx <= 0.4 or ry <= 0.4:
        return
    x0 = max(0, int(cx - rx - 1))
    x1 = min(w - 1, int(cx + rx + 1))
    y0 = max(0, int(cy - ry - 1))
    y1 = min(h - 1, int(cy + ry + 1))
    sl_pal = [SL_DEEP, SL_SHAD, SL_BASE, SL_LIT, SL_SPEC]
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d2 = dx * dx + dy * dy
            if d2 <= 1.0:
                nz = math.sqrt(max(0.0, 1.0 - d2))
                diff = max(0.0, -dx * 0.52 - dy * 0.65 + nz * 0.55)
                val = 0.14 + diff * 0.78 + ((1.0 - nz) ** 2.4) * 0.22
                if math.hypot(dx + 0.36, dy + 0.42) < 0.24:
                    val = 0.97
                use_pal = sl_pal
                if red_vein > 0.0 and value_noise(x * 0.22, y * 0.22) < red_vein:
                    use_pal = CRIMSON_FLESH_RAMP
                col = pick_dither(use_pal, val, x, y, strength=0.14)
                px[x, y] = (col[0], col[1], col[2], alpha)


def _draw_curled_girl_figure(px, w, h, cx, cy, tint_slime=0.0, shiver_x=0.0, alpha=255):
    """Draw the peasant girl curled tightly in a fetal position on her side (head left, knees tucked right).
    When tint_slime > 0, blends her clean medieval colors softly into translucent green slime.
    """
    gx = cx + shiver_x
    gy = cy

    def c(base_col):
        col = _blend(base_col, SL_BASE, tint_slime) if tint_slime > 0.0 else base_col
        return (col[0], col[1], col[2], alpha)

    # Curled tucked bare legs & feet (right side of curled body)
    _flat_ellipse(px, w, h, gx + 6.5, gy + 3.2, 4.2, 2.8, c(P_SKIN_DK))
    _flat_ellipse(px, w, h, gx + 6.0, gy + 2.8, 3.6, 2.2, c(P_SKIN_MID))
    _flat_ellipse(px, w, h, gx + 5.2, gy + 2.2, 2.4, 1.5, c(P_SKIN_HI))
    # Bare feet tucked under knees
    _flat_ellipse(px, w, h, gx + 3.5, gy + 5.8, 2.6, 1.4, c(P_SKIN_DK))
    _flat_ellipse(px, w, h, gx + 3.2, gy + 5.4, 2.0, 1.1, c(P_SKIN_HI))

    # Curled cream peasant dress skirt draped over curled hips/thighs
    _flat_ellipse(px, w, h, gx + 2.2, gy + 1.8, 6.4, 4.6, c(P_DRESS_DK))
    _flat_ellipse(px, w, h, gx + 1.8, gy + 1.0, 5.6, 3.9, c(P_DRESS_MID))
    _flat_ellipse(px, w, h, gx + 1.0, gy + 0.0, 4.4, 2.6, c(P_DRESS_HI))

    # Dusty-slate peasant bodice arched across curled back/torso
    _flat_ellipse(px, w, h, gx - 2.6, gy - 0.5, 4.6, 4.2, c(P_BODICE_DK))
    _flat_ellipse(px, w, h, gx - 2.8, gy - 1.2, 4.0, 3.4, c(P_BODICE_MID))
    _flat_ellipse(px, w, h, gx - 3.2, gy - 2.2, 2.8, 2.0, c(P_BODICE_HI))

    # Puffed cream sleeve & pale arm wrapped tightly around tucked knees
    _flat_ellipse(px, w, h, gx - 1.5, gy + 1.2, 2.6, 2.3, c(P_DRESS_HI))
    _flat_line(px, w, h, gx - 0.8, gy + 1.8, gx + 4.4, gy + 2.4, 1.35, c(P_SKIN_MID))
    _flat_line(px, w, h, gx - 0.8, gy + 1.3, gx + 4.0, gy + 1.9, 0.95, c(P_SKIN_HI))

    # Bowed head tucked toward chest (left side) with warm brown hair
    hx, hy = gx - 6.8, gy - 2.2
    _flat_ellipse(px, w, h, hx - 0.4, hy - 0.4, 4.6, 4.4, c(P_HAIR_DK))
    _flat_ellipse(px, w, h, hx - 0.8, hy - 1.2, 3.8, 3.4, c(P_HAIR_MID))
    _flat_ellipse(px, w, h, hx - 1.4, hy - 2.2, 2.2, 1.5, c(P_HAIR_HI))
    # Pale face tucked down toward knees
    _flat_ellipse(px, w, h, hx + 1.6, hy + 1.0, 3.0, 2.9, c(P_SKIN_MID))
    _flat_ellipse(px, w, h, hx + 1.2, hy + 0.4, 2.3, 2.1, c(P_SKIN_HI))
    # Hair bangs & trailing brown strand across cheek
    _flat_ellipse(px, w, h, hx + 0.6, hy - 1.6, 3.4, 1.6, c(P_HAIR_DK))
    _flat_line(px, w, h, hx - 3.6, hy + 1.0, hx - 5.2, hy + 5.2, 1.3, c(P_HAIR_MID))

    # Delicate closed/shut terrified eye (Lady-style 1px dark line)
    if tint_slime < 0.45:
        _put(px, w, h, hx + 2.2, hy + 0.8, (36, 24, 22, alpha))
        _put(px, w, h, hx + 3.0, hy + 0.8, (36, 24, 22, alpha))


# ---------------------------------------------------------------------------
# 1. Little Girl Vessel Sprite Sheet (44x52 base * 3 -> 132x156)
#    Clean lady_forge.py style: stagger_walk, collapse, curled_legs, curled_torso, curled_head
# ---------------------------------------------------------------------------

def draw_girl_frame(state, f, total_frames):
    w, h = 44, 52
    img = PixelGrid(w, h)
    px = img.load()
    t = f / float(max(1, total_frames))
    phase = t * math.tau

    cx = 22.0

    if state == "stagger_walk":
        # Slow exhausted staggered limp matching lady_forge clean 3-tone style
        # Limp cycle: heavy stumble dip on frames 2-3 & 6-7
        stumble = math.sin(phase)
        bob = 1.6 if f in (2, 3) else (-0.8 if f in (0, 4) else 0.6)
        lean = 2.4 + math.sin(phase) * 1.4
        stride = math.sin(phase) * 3.6

        # Ground shadow
        _flat_ellipse(px, w, h, cx, 46.5, 9.0, 2.4, (18, 26, 20, 105))

        # Bare feet & slender ankles
        lx = cx - 2.4 - stride * 0.65
        rx = cx + 2.4 + stride * 0.65
        _flat_rect(px, w, h, lx - 1, 39, lx + 1, 45, P_SKIN_DK)
        _flat_rect(px, w, h, lx - 1, 39, lx, 44, P_SKIN_MID)
        _flat_rect(px, w, h, lx - 1, 44, lx + 2, 45, P_SKIN_HI)

        _flat_rect(px, w, h, rx - 1, 39, rx + 1, 45, P_SKIN_DK)
        _flat_rect(px, w, h, rx - 1, 39, rx, 44, P_SKIN_MID)
        _flat_rect(px, w, h, rx - 1, 44, rx + 2, 45, P_SKIN_HI)

        hip_y = int(round(29 + bob))
        torso_y = int(round(19 + bob))
        head_y = int(round(12 + bob))

        # Pleated cream linen skirt (Lady-style crisp vertical pleats!)
        for y in range(hip_y, 41):
            u = (y - hip_y) / 12.0
            hw = 4.6 + u * 3.6
            sw = lean * 0.25
            for x in range(int(cx - hw + sw), int(cx + hw + sw) + 1):
                pleat = (x + int(u * 2)) % 3
                if pleat == 0:
                    col = P_DRESS_DK
                elif x < cx + sw:
                    col = P_DRESS_HI
                else:
                    col = P_DRESS_MID
                _put(px, w, h, x, y, col)
        # Dusty-slate hem band
        _flat_rect(px, w, h, cx - 7 + lean * 0.25, 39, cx + 7 + lean * 0.25, 40, P_BODICE_MID)

        # Dusty-slate peasant bodice & cream puffed sleeves
        tx = cx + lean * 0.55
        _flat_rect(px, w, h, tx - 4, torso_y, tx + 4, hip_y, P_BODICE_DK)
        _flat_rect(px, w, h, tx - 4, torso_y, tx + 2, hip_y, P_BODICE_MID)
        _flat_rect(px, w, h, tx - 3, torso_y + 1, tx, hip_y - 1, P_BODICE_HI)
        # Cream blouse collar & shoulder puffs
        _flat_ellipse(px, w, h, tx - 4.4, torso_y + 2.0, 2.5, 2.6, P_DRESS_HI)
        _flat_ellipse(px, w, h, tx + 4.4, torso_y + 2.0, 2.5, 2.6, P_DRESS_MID)

        # Arms: left arm clutching stomach/ribs, right arm reaching weakly forward for balance
        _flat_line(px, w, h, tx - 4.2, torso_y + 3.5, tx + 0.4, hip_y - 1.0, 1.3, P_SKIN_MID)
        _flat_line(px, w, h, tx + 4.2, torso_y + 3.2, tx + 7.2 + stumble * 1.2, torso_y + 7.5, 1.25, P_SKIN_HI)

        # Head + chestnut hair (Lady proportions & crisp 3-tone shading)
        hx = cx + lean
        _flat_ellipse(px, w, h, hx - 0.6, head_y, 5.2, 5.2, P_HAIR_DK)
        _flat_ellipse(px, w, h, hx - 1.2, head_y - 0.8, 4.4, 4.2, P_HAIR_MID)
        _flat_ellipse(px, w, h, hx - 2.0, head_y - 2.2, 2.4, 1.6, P_HAIR_HI)
        # Trailing chestnut ponytail/hair behind
        _flat_line(px, w, h, hx - 4.2, head_y + 1.5, hx - 6.4, head_y + 8.5, 1.7, P_HAIR_DK)
        _flat_line(px, w, h, hx - 4.4, head_y + 1.5, hx - 6.0, head_y + 7.2, 1.1, P_HAIR_MID)
        # Face
        _flat_ellipse(px, w, h, hx + 1.2, head_y + 1.0, 3.6, 3.8, P_SKIN_DK)
        _flat_ellipse(px, w, h, hx + 1.0, head_y + 0.6, 3.2, 3.3, P_SKIN_MID)
        _flat_ellipse(px, w, h, hx + 0.6, head_y + 0.0, 2.4, 2.4, P_SKIN_HI)
        # Hair bangs dipping over brow
        _flat_ellipse(px, w, h, hx + 0.5, head_y - 2.5, 4.2, 1.9, P_HAIR_DK)
        _flat_ellipse(px, w, h, hx - 0.2, head_y - 3.0, 3.2, 1.2, P_HAIR_MID)

        img = apply_ink_outline(img, LADY_OUTLINE)
        px = img.load()
        # Wide exhausted eyes (Lady dot style)
        _put(px, w, h, hx + 1.2, head_y + 1.0, LADY_OUTLINE)
        _put(px, w, h, hx + 3.2, head_y + 1.0, LADY_OUTLINE)
        _put(px, w, h, hx + 2.2, head_y + 3.0, (132, 74, 72, 255))
        return img

    elif state == "collapse":
        # Slow fall to knees -> collapsing curled onto the grass
        u = f / float(max(1, total_frames - 1))
        if u < 0.55:
            # Dropping onto knees & pitching forward
            k = u / 0.55
            drop_y = k * 10.0
            _flat_ellipse(px, w, h, cx, 46.5, 9.5 + k * 2.5, 2.5, (18, 26, 20, 110))
            hip_y = int(round(30 + drop_y))
            torso_y = int(round(21 + drop_y * 1.15))
            head_y = int(round(14 + drop_y * 1.35))
            lean = 2.0 + k * 4.0

            # Bent legs & knees touching grass
            _flat_ellipse(px, w, h, cx - 2.5, 44.2, 2.8, 1.8, P_SKIN_MID)
            _flat_ellipse(px, w, h, cx + 2.5, 44.2, 2.8, 1.8, P_SKIN_HI)
            # Forward-draping pleated cream skirt pooling over knees (matches stagger_walk pleats)
            skirt_top = int(round(hip_y - 1))
            skirt_bot = 44
            for y in range(skirt_top, skirt_bot + 1):
                su = (y - skirt_top) / float(max(1, skirt_bot - skirt_top))
                hw = 4.4 + su * (3.2 + k * 1.4)
                sw = lean * (0.25 + su * 0.25)
                for x in range(int(cx - hw + sw), int(cx + hw + sw) + 1):
                    pleat = (x + int(su * 2)) % 3
                    col = P_DRESS_DK if pleat == 0 else (P_DRESS_HI if x < cx + sw else P_DRESS_MID)
                    _put(px, w, h, x, y, col)
            _flat_rect(px, w, h, cx - 6 + lean * 0.35, 43, cx + 6 + lean * 0.35, 44, P_BODICE_MID)
            # Bodice pitching forward
            bx = cx + lean * 0.55
            _flat_rect(px, w, h, bx - 4, torso_y, bx + 4, hip_y, P_BODICE_DK)
            _flat_rect(px, w, h, bx - 4, torso_y, bx + 2, hip_y, P_BODICE_MID)
            _flat_rect(px, w, h, bx - 3, torso_y + 1, bx, hip_y - 1, P_BODICE_HI)
            _flat_ellipse(px, w, h, bx - 3.8, torso_y + 1.8, 2.2, 2.2, P_DRESS_HI)
            # Hands reaching down to brace against the grass
            _flat_line(px, w, h, bx + 2.5, torso_y + 2.8, cx + 6.5 + k * 2.5, 44.2, 1.25, P_SKIN_HI)
            # Head drooping forward with trailing brown hair
            hx = cx + lean
            _flat_ellipse(px, w, h, hx - 0.5, head_y, 5.0, 4.8, P_HAIR_DK)
            _flat_ellipse(px, w, h, hx - 1.0, head_y - 0.8, 4.0, 3.6, P_HAIR_MID)
            _flat_line(px, w, h, hx - 3.8, head_y + 1.5, hx - 5.4, head_y + 7.5, 1.4, P_HAIR_DK)
            _flat_ellipse(px, w, h, hx + 1.4, head_y + 1.2, 3.2, 3.1, P_SKIN_MID)
            _flat_ellipse(px, w, h, hx + 1.0, head_y + 0.6, 2.4, 2.3, P_SKIN_HI)
            img = apply_ink_outline(img, LADY_OUTLINE)
            return img
        else:
            # Curled fully down on the grass
            _flat_ellipse(px, w, h, cx, 44.5, 13.5, 3.4, (18, 26, 20, 115))
            _draw_curled_girl_figure(px, w, h, cx, 39.5, tint_slime=0.0, shiver_x=(-0.5 if f % 2 else 0.5))
            return apply_ink_outline(img, LADY_OUTLINE)

    # Curled on the grass while slime slowly sticks to: legs -> torso -> head!
    shiver = (-0.8 if f % 2 == 0 else 0.8) if state != "curled_head" else math.sin(phase) * 0.6
    _flat_ellipse(px, w, h, cx, 44.8, 14.5 + (3.0 if state == "curled_head" else 0.0), 3.6, (18, 36, 22, 120))
    _draw_curled_girl_figure(
        px, w, h, cx, 39.5,
        tint_slime=0.18 if state == "curled_head" else 0.0,
        shiver_x=shiver,
    )

    pulse = math.sin(phase) * 0.65
    if state == "curled_legs":
        # Glossy green slime slowly clinging & spreading over her tucked legs & feet (right side)
        _draw_glossy_slime_blob(px, w, h, cx + 8.5, 42.0, 5.4 + t * 2.2, 4.2 + t * 1.4)
        _draw_glossy_slime_blob(px, w, h, cx + 4.8, 44.2, 4.4 + t * 1.6, 2.8 + pulse * 0.4)
        # Sticky tendrils creeping onto shins
        _draw_glossy_slime_blob(px, w, h, cx + 5.8, 39.2, 2.4 + t * 1.5, 2.2 + t * 0.9)

    elif state == "curled_torso":
        # Slime covers legs AND slowly creeps across her curled hips, dress, back, and clutched arms
        _draw_glossy_slime_blob(px, w, h, cx + 8.2, 41.8, 7.2, 5.4)
        _draw_glossy_slime_blob(px, w, h, cx + 2.4, 41.4, 6.2 + t * 2.4, 5.2 + t * 1.8)
        _draw_glossy_slime_blob(px, w, h, cx - 1.2, 38.6, 4.0 + t * 2.8, 3.8 + t * 2.0)
        # Dripping ooze skirt around the grass
        _draw_glossy_slime_blob(px, w, h, cx + 3.5, 45.0, 9.5, 2.4 + pulse * 0.3)

    elif state == "curled_head":
        # Slime creeps slowly over shoulders, neck, hair, and head, swelling into the melted slime mound!
        prog = f / float(max(1, total_frames - 1))
        # Outer swelling translucent green mound framing the curled girl
        _draw_glossy_slime_blob(px, w, h, cx + 6.5, 41.0, 8.2, 6.6)
        _draw_glossy_slime_blob(px, w, h, cx + 0.5, 39.6, 9.4 + prog * 2.5, 7.2 + prog * 2.8)
        _draw_glossy_slime_blob(px, w, h, cx - 5.5, 39.0 - prog * 1.2, 5.0 + prog * 4.4, 4.8 + prog * 4.0)
        # Re-draw her faint curled silhouette THROUGH the translucent green slime!
        _draw_curled_girl_figure(px, w, h, cx, 39.5, tint_slime=0.35 + prog * 0.22, shiver_x=shiver * 0.4)
        # Translucent specular jelly highlight arc across top of the forming slime pile
        _flat_ellipse(px, w, h, cx - 3.5, 32.5 - prog * 1.5, 3.8, 1.5, SL_SPEC)
        _flat_ellipse(px, w, h, cx + 4.5, 34.5, 2.4, 1.1, SL_LIT)

    return apply_ink_outline(img, LADY_OUTLINE)


# ---------------------------------------------------------------------------
# 2. THE MERGED Elite Sprite Sheet (56x52 base * 3 -> 168x156)
#    Green Melted Slime Monster with the Girl Curling Up INSIDE the Slime Pile!
# ---------------------------------------------------------------------------

def draw_merged_frame(state, f, total_frames):
    w, h = 56, 52
    img = PixelGrid(w, h)
    px = img.load()
    t = f / float(max(1, total_frames))
    phase = t * math.tau

    cx = 28.0
    base_y = 43.0
    rx = 18.5
    ry = 14.5
    girl_bob = math.sin(phase) * 1.0
    alpha = 255
    is_hit_flash = False
    red_vein_amt = 0.14
    arm_reach = 0.0
    claw_raise = 0.0

    if state == "idle":
        squash = math.sin(phase) * 0.07
        rx *= 1.0 + squash
        ry *= 1.0 - squash * 0.85
    elif state == "stalk":
        # Heavy creeping melted ooze surge forward
        surge = math.sin(phase)
        rx *= 1.0 + surge * 0.14
        ry *= 1.0 - surge * 0.10
        cx += surge * 2.0
        girl_bob = -abs(surge) * 1.4
    elif state == "telegraph_light":
        # Slime pile tenses as a green-reddish claw lash erupts upward toward camera
        rx *= 0.94
        ry *= 1.10
        claw_raise = t
        red_vein_amt = 0.24 + t * 0.14
    elif state == "telegraph_heavy":
        # Slime pile boils wide as TWO long green-reddish arms rip outward from both sides!
        rx *= 1.08 + math.sin(phase * 2.0) * 0.05
        ry *= 1.04
        arm_reach = 0.35 + t * 0.65
        red_vein_amt = 0.28 + t * 0.18
        girl_bob = (-1.0 if f % 2 == 0 else 1.0) * 1.2
    elif state == "hit":
        imp = math.sin(t * math.pi)
        rx *= 1.0 + imp * 0.22
        ry *= 1.0 - imp * 0.20
        is_hit_flash = f in (0, 1)
    elif state == "stagger":
        # Melted pile sags wide and flattened, exposing the curled girl clearly inside
        rx *= 1.18
        ry *= 0.78
        girl_bob = 2.6 + math.sin(phase * 2.0) * 0.6
        red_vein_amt = 0.08
    elif state == "death":
        rx *= 1.0 + t * 0.42
        ry *= max(0.22, 1.0 - t * 0.78)
        girl_bob = t * 5.0
        alpha = int(255 * max(0.0, 1.0 - max(0.0, (t - 0.38) / 0.62)))

    # 1. Ground melted ooze puddle shadow
    if alpha > 35:
        for y in range(41, 50):
            for x in range(3, w - 3):
                d2 = ((x - cx) / (rx + 4.0)) ** 2 + ((y - 45.2) / 3.8) ** 2
                if d2 <= 1.0:
                    px[x, y] = (18, 46, 28, int(125 * (alpha / 255.0)))

    # 2. Melted green slime monster main mound (flat oozing bottom + lumpy melted top dome)
    dome_cy = base_y - ry * 0.58
    sl_pal = HIT_RAMP if is_hit_flash else [SL_DEEP, SL_SHAD, SL_BASE, SL_LIT, SL_SPEC]
    for y in range(4, h - 2):
        for x in range(2, w - 2):
            # Organic melting wavy contour around the mound
            melt_wave = math.sin(x * 0.38 + phase) * 1.1 + math.cos(x * 0.21 - phase * 0.5) * 0.8
            dx = (x - cx) / max(1.0, rx + (2.5 if y > base_y - 6 else 0.0))
            dy = (y - dome_cy) / max(1.0, ry)
            if dy > 0:
                dy *= 1.55  # heavy melted flat-spreading base
            # Slightly melted drooping skirt puddles at bottom
            skirt_boost = 0.0
            if 0.15 < dy < 1.18:
                skirt_boost = max(0.0, math.sin(x * 0.52 + phase) * 0.14)
            d2 = dx * dx + (dy - melt_wave * 0.04) ** 2 - skirt_boost
            if d2 <= 1.0:
                nz = math.sqrt(max(0.0, 1.0 - max(0.0, d2)))
                diff = max(0.0, -dx * 0.48 - dy * 0.64 + nz * 0.58)
                rim = ((1.0 - nz) ** 2.4) * 0.25
                lum = 0.15 + diff * 0.76 + rim
                use_pal = sl_pal
                if not is_hit_flash and red_vein_amt > 0.0 and dy > -0.15:
                    vn = value_noise(x * 0.22 + phase * 0.15, y * 0.22)
                    if vn < red_vein_amt * (0.45 + 0.55 * max(0.0, dy)):
                        use_pal = CRIMSON_FLESH_RAMP
                col = pick_dither(use_pal, lum, x, y, strength=0.14)
                px[x, y] = (col[0], col[1], col[2], alpha)

    # Extra melted dripping lobes oozing around the base
    for lx_off, ly_off, lrx, lry in (
        (-rx * 0.78, 1.0, 5.2, 3.0),
        (rx * 0.78, 1.2, 5.4, 3.1),
        (-rx * 0.36, 2.2, 4.6, 2.4),
        (rx * 0.32, 2.4, 4.8, 2.5),
    ):
        if not is_hit_flash:
            _draw_glossy_slime_blob(px, w, h, cx + lx_off, base_y + ly_off - 2.0, lrx, lry, alpha=alpha, red_vein=red_vein_amt * 0.6)

    # 3. THE GIRL CURLING UP INSIDE THE TRANSLUCENT GREEN SLIME PILE!
    if alpha > 50 and not is_hit_flash:
        girl_cy = dome_cy + 2.8 + girl_bob
        # Darker translucent cavity halo inside the slime so her curled silhouette pops immediately!
        _flat_ellipse(px, w, h, cx - 0.5, girl_cy + 0.5, 11.2, 7.6, (28, 86, 48, alpha))
        _draw_curled_girl_figure(
            px, w, h, cx + 0.5, girl_cy + 1.0,
            tint_slime=0.30 if state != "stagger" else 0.18,
            shiver_x=0.0,
            alpha=alpha,
        )
        # Translucent glossy green jelly membrane glaze & specular sheen OVER the curled girl!
        for y in range(int(dome_cy - ry), int(base_y + 2)):
            for x in range(int(cx - 12), int(cx + 13)):
                if 0 <= x < w and 0 <= y < h and px[x, y][3] > 0:
                    # Subtle diagonal glossy refraction bands across the slime dome surface
                    if ((x + y) % 5 == 0 and y < dome_cy + 2) or (y > base_y - 5 and (x + y) % 3 == 0):
                        px[x, y] = _blend(px[x, y], SL_LIT, 0.28)
        # Crisp glossy jelly highlights & tiny rising slime bubbles
        _flat_ellipse(px, w, h, cx - 7.5, dome_cy - ry * 0.48, 3.6, 1.5, (SL_SPEC[0], SL_SPEC[1], SL_SPEC[2], alpha))
        _flat_ellipse(px, w, h, cx - 10.5, dome_cy - ry * 0.20, 1.5, 1.1, (SL_SPEC[0], SL_SPEC[1], SL_SPEC[2], alpha))
        for bi in range(3):
            bp = (t + bi * 0.33) % 1.0
            bx = int(cx + (-9 + bi * 9))
            by = int(base_y - 4 - bp * (ry * 1.1))
            if 2 <= bx < w - 2 and 2 <= by < h - 2:
                px[bx, by] = (SL_SPEC[0], SL_SPEC[1], SL_SPEC[2], alpha)

    # 4. Erupting green-reddish tendrils/arms during Light & Heavy fourth-wall telegraphs!
    if state == "telegraph_light" and alpha > 50:
        # One elongated green-reddish claw whipping upward from the right flank of the slime pile
        sx, sy = cx + 11.0, dome_cy - 1.0
        ex, ey = min(w - 4.0, cx + 17.0 + claw_raise * 6.0), max(5.0, dome_cy - 10.0 - claw_raise * 6.0)
        draw_capsule(px, w, h, sx, sy, ex, ey, 3.4, 2.2, SLIME_GREEN_RAMP, CRIMSON_FLESH_RAMP, vein_thresh=0.52, alpha=alpha)
        for ci in (-1, 0, 1):
            ang = -0.8 + ci * 0.45
            draw_capsule(px, w, h, ex, ey, ex + math.cos(ang) * 4.5, ey + math.sin(ang) * 4.5, 1.2, 0.6, CRIMSON_FLESH_RAMP, SLIME_GREEN_RAMP, alpha=alpha)

    elif state == "telegraph_heavy" and alpha > 50:
        # TWO thick green-reddish arms tearing upward & outward from both flanks (strictly inside frame bounds)
        for side in (-1.0, 1.0):
            sx = cx + side * 11.0
            sy = dome_cy + 0.5
            mx = cx + side * (15.0 + arm_reach * 2.6)
            my = dome_cy - 5.5 - arm_reach * 3.2
            ex = max(6.5, min(w - 7.5, cx + side * (17.5 + arm_reach * 3.0)))
            ey = max(8.0, dome_cy - 9.5 - arm_reach * 5.2)
            draw_capsule(px, w, h, sx, sy, mx, my, 3.6, 2.8, SLIME_GREEN_RAMP, CRIMSON_FLESH_RAMP, vein_thresh=0.50, alpha=alpha)
            draw_capsule(px, w, h, mx, my, ex, ey, 2.8, 2.1, CRIMSON_FLESH_RAMP, SLIME_GREEN_RAMP, vein_thresh=0.46, alpha=alpha)
            for ci in (-1, 0, 1):
                base_ang = (-0.65 if side > 0 else math.pi + 0.65)
                ang = base_ang + ci * 0.44
                draw_capsule(px, w, h, ex, ey, ex + math.cos(ang) * 3.4, ey + math.sin(ang) * 3.4, 1.05, 0.55, HIT_RAMP, CRIMSON_FLESH_RAMP, alpha=alpha)

    # 5. Death droplets splashing outward
    if state == "death" and f >= 2 and alpha > 25:
        for i in range(6):
            ang = (i / 6.0) * math.tau + 0.35
            dist = rx * (0.7 + t * 0.45)
            dx = int(cx + math.cos(ang) * dist)
            dy = int(base_y - 4 + math.sin(ang) * (dist * 0.32) - (1.0 - t) * 5)
            if 2 <= dx < w - 2 and 2 <= dy < h - 2:
                _flat_ellipse(px, w, h, dx, dy, 1.4, 1.4, (SL_LIT[0], SL_LIT[1], SL_LIT[2], alpha))

    if alpha > 35:
        img = apply_ink_outline(img, SLIME_OUTLINE)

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

    # 1. Girl Vessel sheet (clean lady_forge style: stagger_walk -> collapse -> slime sticking to legs -> torso -> head)
    girl_states = [
        ("stagger_walk", 8, 6, True),
        ("collapse", 6, 5, False),
        ("curled_legs", 6, 5, True),
        ("curled_torso", 6, 5, True),
        ("curled_head", 6, 4, False),
    ]
    fw, fh, scale = 44, 52, 3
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

    # 2. The Merged Elite sheet (green melted slime monster with the girl curled inside!)
    merged_states = [
        ("idle", 6, 6, True),
        ("stalk", 6, 8, True),
        ("telegraph_light", 6, 10, False),
        ("telegraph_heavy", 6, 10, False),
        ("hit", 4, 18, False),
        ("stagger", 6, 7, True),
        ("death", 8, 10, False),
    ]
    mfw, mfh, mscale = 56, 52, 3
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
