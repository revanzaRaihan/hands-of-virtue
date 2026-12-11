"""Forge dark-fantasy pixel-art assets for the Hands of Virtue prologue:
- assets/prologue_flesh_clock.png      (Fear & Hunger skin-and-bone horror turning clock, matching boss_head_forge.py)
- assets/prologue_bone_pointer.png     (Stationary carved bone zenith pointer)
- assets/prologue_letter_parchment.png (Fullscreen pixel-art parchment matching Lady's note in letter_forge.py)
"""

import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]

# --- Exact Fear & Hunger Skin-Horror Palette from boss_head_forge.py ---
INK         = (8, 5, 7, 255)
SHADOW_DEEP = (20, 9, 15, 255)
BRUISE_DK   = (42, 16, 26, 255)
BRUISE_MID  = (72, 28, 34, 255)
FLESH_RUST  = (108, 56, 42, 255)
OCHRE_MID   = (146, 104, 68, 255)
BONE_MID    = (184, 154, 112, 255)
BONE_LIGHT  = (216, 196, 154, 255)
IVORY_HI    = (242, 230, 198, 255)

HORN_0      = (14, 9, 12, 255)
HORN_1      = (38, 22, 26, 255)
HORN_2      = (74, 52, 46, 255)
HORN_3      = (118, 96, 78, 255)
HORN_4      = (166, 146, 118, 255)
HORN_5      = (214, 198, 166, 255)
HORN_HI     = (242, 232, 206, 255)

EYE_HALO    = (176, 98, 46)
EYE_MID     = (242, 194, 116, 255)
EYE_CORE    = (255, 250, 224, 255)

FLESH_RAMP = [
    INK,
    SHADOW_DEEP,
    BRUISE_DK,
    BRUISE_MID,
    FLESH_RUST,
    OCHRE_MID,
    BONE_MID,
    BONE_LIGHT,
    IVORY_HI,
]

HORN_RAMP = [
    INK,
    HORN_0,
    HORN_1,
    HORN_2,
    HORN_3,
    HORN_4,
    HORN_5,
    HORN_HI,
]

# --- Exact Vintage Deed Parchment Palette from letter_forge.py ---
OUTLINE     = (32, 22, 16, 255)
PAPER_HI    = (244, 232, 202, 255)
PAPER_MAIN  = (232, 214, 178, 255)
PAPER_MID   = (212, 190, 150, 255)
PAPER_AGE   = (186, 158, 116, 255)
PAPER_DARK  = (154, 124, 86, 255)
CREASE_DARK = (176, 148, 108, 255)
CREASE_HI   = (248, 238, 212, 255)
WAX_OUT     = (58, 16, 14, 255)
WAX_DARK    = (124, 28, 24, 255)
WAX_MID     = (168, 42, 34, 255)
WAX_HI      = (216, 78, 62, 255)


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


def fbm(x, y):
    return (
        value_noise(x, y) * 0.52
        + value_noise(x * 2.13, y * 2.13) * 0.31
        + value_noise(x * 4.27, y * 4.27) * 0.17
    )


def pick_ramp(ramp, val, x, y, hatch=0.0):
    v = val - hatch
    idx_f = max(0.0, min(len(ramp) - 1.001, v * (len(ramp) - 1)))
    i = int(idx_f)
    frac = idx_f - i
    bayer = BAYER_4X4[y & 3][x & 3] / 16.0
    return ramp[min(len(ramp) - 1, i + (1 if frac > bayer else 0))]


def ink_hatch(x, y, lum):
    """Painterly cross-hatching in mid-shadows (Fear & Hunger ink grit)."""
    h = 0.0
    if 0.14 < lum < 0.48:
        if (x + y * 2) % 5 == 0:
            h += 0.10
    if 0.08 < lum < 0.30:
        if (x * 2 - y) % 6 == 0:
            h += 0.12
    return h


def dist_segment(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 <= 1e-6:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    cx, cy = ax + t * vx, ay + t * vy
    return math.hypot(px - cx, py - cy), t


def blend_ember_glow(surf, cx, cy, radius, intensity=0.65):
    w, h = surf.get_size()
    r_int = int(math.ceil(radius))
    for y in range(max(0, int(cy - r_int)), min(h, int(cy + r_int) + 1)):
        for x in range(max(0, int(cx - r_int)), min(w, int(cx + r_int) + 1)):
            d = math.hypot(x - cx, y - cy)
            if d < radius:
                t = 1.0 - d / radius
                bayer = BAYER_4X4[y & 3][x & 3] / 16.0
                if t * t > bayer * 0.65:
                    br, bg, bb, ba = surf.get_at((x, y))
                    if ba > 0:
                        a = t * intensity
                        surf.set_at(
                            (x, y),
                            (
                                min(255, int(br + EYE_HALO[0] * a)),
                                min(255, int(bg + EYE_HALO[1] * a)),
                                min(255, int(bb + EYE_HALO[2] * a)),
                                ba,
                            ),
                        )


# ---------------------------------------------------------------------------
# Sculpted 3D-Heightfield Pixel Medallions (112x112 native, Fear & Hunger style)
# ---------------------------------------------------------------------------

def _make_medallion_base(size=112):
    """Recessed circular socket with bruised stretched-skin rim and surgical stitches."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size * 0.5
    r_outer = size * 0.485
    r_inner = size * 0.405

    for y in range(size):
        dy = y - c
        for x in range(size):
            dx = x - c
            d = math.hypot(dx, dy)
            n_edge = (fbm(x * 0.14, y * 0.14) - 0.5) * 2.2
            if d > r_outer + n_edge:
                continue
            if d > r_outer - 1.5 + n_edge:
                surf.set_at((x, y), INK)
                continue

            ang = math.atan2(dy, dx)
            if d >= r_inner:
                # Raised taut fleshy-bone bezel ring with creases & bruised folds
                rt = (d - r_inner) / max(1.0, r_outer - r_inner)
                arch = math.sin(rt * math.pi)
                ndotl = max(0.0, (-dx / max(1.0, d)) * 0.35 + (-dy / max(1.0, d)) * 0.65 + arch * 0.65)
                stain = (fbm(x * 0.13, y * 0.13) - 0.5) * 0.28
                fold = math.sin(ang * 12.0 + fbm(x * 0.1, y * 0.1) * 2.2) * 0.08
                lum = 0.14 + ndotl * 0.52 + arch * 0.18 + stain + fold
                if abs(rt - 0.06) < 0.06:
                    surf.set_at((x, y), INK)
                else:
                    surf.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))
            else:
                # Deep recessed pit behind the symbol
                pit_t = d / r_inner
                grain = (fbm(x * 0.16, y * 0.16) - 0.5) * 0.14
                lum = 0.06 + (1.0 - pit_t * pit_t) * 0.11 + grain
                surf.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # Surgical sinew stitches tacking the fleshy socket rim
    num_stitches = 16
    for i in range(num_stitches):
        ang = (i / num_stitches) * math.tau + 0.12
        ca, sa = math.cos(ang), math.sin(ang)
        for s in range(-3, 4):
            sx = int(round(c + ca * (r_inner + 4.0 + s * 0.85)))
            sy = int(round(c + sa * (r_inner + 4.0 + s * 0.85)))
            if 0 <= sx < size and 0 <= sy < size:
                surf.set_at((sx, sy), INK if abs(s) <= 2 else BRUISE_DK)
                # Tiny dark puncture holes at stitch ends
                if abs(s) == 3:
                    surf.set_at((sx, sy), SHADOW_DEEP)
    return surf, c, r_inner


def forge_medallion_sun(size=112):
    """XII — The Sun (Glory of Humanity): Radiant carved ivory-bone & ember solar idol."""
    surf, c, r_inner = _make_medallion_base(size)

    # First pass: sculpted radial flame rays + central crowned solar face heightfield
    hmap = {}
    for y in range(size):
        dy = y - c
        for x in range(size):
            dx = x - c
            d = math.hypot(dx, dy)
            if d >= r_inner - 1.5:
                continue
            ang = math.atan2(dy, dx)

            # 16 alternating long undulating rays & shorter sharp rays
            wave_l = math.sin(ang * 8.0 + math.sin(d * 0.18) * 0.7)
            wave_s = math.cos(ang * 16.0)
            ray_r = 22.0 + max(0.0, wave_l) * 18.5 + max(0.0, wave_s) * 8.0
            in_ray = d < ray_r

            # Central solar face disc (radius 19)
            r_disc = 19.5
            hv = -1.0
            if d <= r_disc:
                nd = d / r_disc
                dome = math.sqrt(max(0.0, 1.0 - nd * nd))
                # Regal serene brow, nose bridge, hollow solemn eyes, radiant cheeks
                brow = 0.16 * math.exp(-(((x - c) / 11.0) ** 2 + ((y - (c - 5.5)) / 2.6) ** 2))
                eye_l = 0.24 * math.exp(-(((x - (c - 6.2)) / 3.2) ** 2 + ((y - (c - 1.5)) / 2.2) ** 2))
                eye_r = 0.24 * math.exp(-(((x - (c + 6.2)) / 3.2) ** 2 + ((y - (c - 1.5)) / 2.2) ** 2))
                nose = 0.18 * math.exp(-(((x - c) / 2.1) ** 2 + ((y - (c + 2.0)) / 5.2) ** 2))
                lips = 0.10 * math.exp(-(((x - c) / 4.8) ** 2 + ((y - (c + 8.5)) / 1.8) ** 2))
                rim_ring = 0.18 * math.exp(-(((d - (r_disc - 1.6)) / 1.8) ** 2))
                hv = max(0.08, dome * 0.92 + brow + nose + lips + rim_ring - eye_l - eye_r)
            elif in_ray:
                rt = max(0.0, 1.0 - (d - 16.0) / max(1.0, ray_r - 16.0))
                ridge = max(0.0, wave_l) * 0.55 + max(0.0, wave_s) * 0.35
                hv = max(0.04, (rt ** 0.72) * (0.45 + ridge * 0.45))

            if hv > 0.0:
                hmap[(x, y)] = hv

    lx, ly, lz = -0.35, -0.55, 0.75
    for (x, y), hv in hmap.items():
        d = math.hypot(x - c, y - c)
        hl = hmap.get((x - 1, y), 0.0)
        hr = hmap.get((x + 1, y), 0.0)
        hu = hmap.get((x, y - 1), 0.0)
        hd = hmap.get((x, y + 1), 0.0)

        # Crisp dark ink contour around silhouette
        if hl == 0.0 or hr == 0.0 or hu == 0.0 or hd == 0.0:
            surf.set_at((x, y), INK)
            continue

        nx, ny, nz = (hl - hr) * 3.0, (hu - hd) * 3.0, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        ndotl = max(0.0, (nx * lx + ny * ly + nz * lz) * inv)
        stain = (fbm(x * 0.16, y * 0.16) - 0.5) * 0.22
        lum = 0.34 + ndotl * 0.62 + hv * 0.16 + stain
        if d < 20.5 and abs(d - 19.2) < 1.1:
            surf.set_at((x, y), INK)
        else:
            surf.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # Glowing solemn golden eyes inside the sun's visage
    for ex, ey in ((int(c - 6), int(c - 2)), (int(c + 6), int(c - 2))):
        surf.set_at((ex, ey), EYE_CORE)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            surf.set_at((ex + dx, ey + dy), EYE_MID)

    blend_ember_glow(surf, c, c, 36.0, intensity=0.52)
    return surf


def forge_medallion_eclipse(size=112):
    """III — The Eclipse (Misfortune): Pitch-black devouring void tearing charred flesh & burning corona."""
    surf, c, r_inner = _make_medallion_base(size)

    r_void = 18.5
    for y in range(size):
        dy = y - c
        for x in range(size):
            dx = x - c
            d = math.hypot(dx, dy)
            if d >= r_inner - 1.5:
                continue
            ang = math.atan2(dy, dx)
            n1 = fbm(x * 0.15, y * 0.15)
            n2 = fbm(x * 0.28 + 11.0, y * 0.28 - 7.0)

            # Jagged cracked corona flares ripping outward from the black eclipse core
            jagged = abs(math.sin(ang * 7.0 + n1 * 3.2)) * 16.5 + abs(math.cos(ang * 13.0 - n2 * 2.5)) * 9.5
            r_corona = r_void + 5.0 + jagged

            if d < r_void - 1.2 + (n2 - 0.5) * 1.4:
                # Devouring abyssal void sphere with subtle bruised curve
                vt = d / r_void
                col = INK if vt < 0.78 else (SHADOW_DEEP if (BAYER_4X4[y & 3][x & 3] / 16.0) < vt else INK)
                surf.set_at((x, y), col)
            elif d <= r_void + 3.0:
                # Searing molten-ivory eclipse rim
                bayer = BAYER_4X4[y & 3][x & 3] / 16.0
                edge_t = 1.0 - abs(d - (r_void + 0.6)) / 2.6
                if edge_t > 0.62:
                    surf.set_at((x, y), EYE_CORE)
                elif edge_t > bayer * 0.68:
                    surf.set_at((x, y), EYE_MID)
                else:
                    surf.set_at((x, y), FLESH_RUST)
            elif d < r_corona:
                # Seared dark crimson-bruised flesh & fractured ember fissures
                ct = 1.0 - (d - r_void) / max(1.0, r_corona - r_void)
                crack = abs(math.sin(ang * 11.0 + d * 0.12 + n1 * 4.0))
                if crack < 0.14 and ct > 0.2:
                    surf.set_at((x, y), INK)
                else:
                    lum = 0.14 + ct * 0.66 + (n1 - 0.5) * 0.24
                    surf.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))
            else:
                # Bruised veins crawling out across the dark socket
                vein = abs(math.sin(ang * 9.0 + n1 * 5.2))
                if vein < 0.085:
                    surf.set_at((x, y), BRUISE_MID if (x + y) % 2 == 0 else BRUISE_DK)

    # Searing ember halo bleeding strictly around the eclipse ring
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        gx = c + math.cos(rad) * (r_void + 1.5)
        gy = c + math.sin(rad) * (r_void + 1.5)
        blend_ember_glow(surf, gx, gy, 11.0, intensity=0.22)
    return surf


def forge_medallion_hand(size=112):
    """VI — The Hand Reaching Upwards (Desperation): Gaunt 3D-sculpted human hand clawing upward."""
    surf, c, r_inner = _make_medallion_base(size)

    # Build anatomical heightfield for a desperate human hand reaching straight UP (toward y=0)
    # Wrist cuff at bottom (y = c+36 .. c+18), palm (c+18 .. c-2), 5 reaching fingers (c-2 .. c-34)
    finger_specs = [
        # (ax, ay, bx, by, r_base, r_tip)
        (c - 15.0, c + 8.0,  c - 26.0, c - 8.0,  4.4, 2.7),  # Thumb reaching left-up
        (c - 10.0, c + 1.0,  c - 13.5, c - 26.0, 3.8, 2.4),  # Index finger
        (c - 2.0,  c - 1.0,  c - 2.0,  c - 32.0, 4.0, 2.5),  # Middle finger (tallest, clawing sky)
        (c + 6.0,  c + 0.0,  c + 9.0,  c - 27.0, 3.7, 2.3),  # Ring finger
        (c + 12.5, c + 4.0,  c + 18.0, c - 17.0, 3.2, 2.0),  # Pinky finger
    ]

    hmap = {}
    is_cuff = {}
    for y in range(size):
        dy = y - c
        for x in range(size):
            dx = x - c
            if math.hypot(dx, dy) >= r_inner - 1.5:
                continue

            hv = -1.0
            cuff_flag = False

            # Torn wrist & scarred forearm stub emerging from bottom abyss
            if c + 14.0 <= y <= c + 42.0:
                wx = (x - c) / (11.5 - max(0.0, y - (c + 18.0)) * 0.08)
                if abs(wx) <= 1.0:
                    wrist_h = math.sqrt(max(0.0, 1.0 - wx * wx)) * 0.78
                    # Leather/iron bound cuff band around y = c+19..c+30
                    if c + 19.0 <= y <= c + 30.0:
                        cuff_flag = True
                        band_ridge = 0.14 if (abs(y - (c + 20.5)) < 1.5 or abs(y - (c + 28.5)) < 1.5) else 0.0
                        wrist_h += 0.15 + band_ridge
                    hv = max(hv, wrist_h)

            # Gaunt palm with sunken center & protruding bony metacarpal ridges
            px_n = (x - c) / 16.5
            py_n = (y - (c + 8.0)) / 13.0
            pd = math.hypot(px_n, py_n)
            if pd <= 1.0:
                palm_h = math.sqrt(max(0.0, 1.0 - pd * pd)) * 0.88
                # Sunken palm hollow & gaunt tendon channels
                hollow = 0.24 * math.exp(-(((x - c) / 7.5) ** 2 + ((y - (c + 9.5)) / 6.0) ** 2))
                knuckles = 0.16 * math.exp(-(((y - (c + 1.0)) / 3.0) ** 2)) * (0.5 + 0.5 * math.cos((x - c) * 0.65))
                palm_h = max(0.05, palm_h - hollow + knuckles)
                if palm_h > hv:
                    hv = palm_h
                    cuff_flag = False

            # Five gaunt reaching fingers with visible joint knuckles
            for ax, ay, bx, by, rb, rt in finger_specs:
                d_seg, t_seg = dist_segment(x, y, ax, ay, bx, by)
                rad = rb + (rt - rb) * t_seg
                # Slight bony knuckle swell at joints t=0.45 and t=0.78
                rad += 0.45 * math.exp(-((t_seg - 0.45) / 0.10) ** 2)
                rad += 0.35 * math.exp(-((t_seg - 0.78) / 0.09) ** 2)
                if d_seg <= rad:
                    fh = math.sqrt(max(0.0, 1.0 - (d_seg / rad) ** 2)) * (0.76 - 0.12 * t_seg)
                    # Crease dark line at knuckle joints
                    if abs(t_seg - 0.46) < 0.035 or abs(t_seg - 0.78) < 0.035:
                        fh *= 0.76
                    if fh > hv:
                        hv = fh
                        cuff_flag = False

            if hv > 0.0:
                hmap[(x, y)] = hv
                is_cuff[(x, y)] = cuff_flag

    lx, ly, lz = -0.30, -0.68, 0.67
    for (x, y), hv in hmap.items():
        hl = hmap.get((x - 1, y), 0.0)
        hr = hmap.get((x + 1, y), 0.0)
        hu = hmap.get((x, y - 1), 0.0)
        hd = hmap.get((x, y + 1), 0.0)

        if hl == 0.0 or hr == 0.0 or hu == 0.0 or hd == 0.0:
            surf.set_at((x, y), INK)
            continue

        nx, ny, nz = (hl - hr) * 3.1, (hu - hd) * 3.1, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        ndotl = max(0.0, (nx * lx + ny * ly + nz * lz) * inv)
        stain = (fbm(x * 0.18, y * 0.18) - 0.5) * 0.24
        # Top-down desperate light illuminating the outstretched fingertips more brightly
        top_light = max(0.0, (c + 18.0 - y) / 56.0) * 0.28
        lum = 0.12 + ndotl * 0.64 + top_light + stain
        ramp = HORN_RAMP if is_cuff.get((x, y)) else FLESH_RAMP
        if is_cuff.get((x, y)):
            lum *= 0.72
        surf.set_at((x, y), pick_ramp(ramp, lum, x, y, ink_hatch(x, y, lum)))

    # Faint desperate ember-gold sparks falling above the outstretched fingertips
    sparks = [
        (int(c - 15), int(c - 32)),
        (int(c - 2), int(c - 38)),
        (int(c + 10), int(c - 33)),
        (int(c + 20), int(c - 24)),
        (int(c - 24), int(c - 18)),
    ]
    for sx, sy in sparks:
        if math.hypot(sx - c, sy - c) < r_inner - 3:
            surf.set_at((sx, sy), EYE_CORE)
            blend_ember_glow(surf, sx, sy, 8.0, intensity=0.45)

    return surf


def forge_medallion_tree(size=112):
    """IX — The Tree (Will of Change): Twisted bone-and-sinew ancient tree blooming with pale ivory-ember buds."""
    surf, c, r_inner = _make_medallion_base(size)

    # Organic branching segments: trunk, roots gripping down, gnarled boughs reaching up
    branches = [
        # Thick gnarled trunk
        (c, c + 17.0, c - 1.5, c - 4.0, 8.2, 6.2),
        (c - 1.5, c - 4.0, c + 1.0, c - 16.0, 6.2, 4.2),
        # Deep roots gripping cracked dark stone below
        (c - 2.0, c + 14.0, c - 15.0, c + 26.0, 5.2, 2.2),
        (c - 15.0, c + 26.0, c - 27.0, c + 30.0, 2.5, 1.3),
        (c - 1.0, c + 16.0, c - 7.5, c + 34.0, 4.0, 1.5),
        (c + 2.0, c + 15.0, c + 13.5, c + 27.0, 5.2, 2.2),
        (c + 13.5, c + 27.0, c + 26.0, c + 31.0, 2.5, 1.3),
        (c + 1.0, c + 16.0, c + 6.5, c + 35.0, 3.8, 1.5),
        # Sprawling upper boughs
        (c - 2.0, c - 5.0, c - 18.0, c - 14.0, 4.6, 2.3),
        (c - 18.0, c - 14.0, c - 29.0, c - 10.0, 2.6, 1.3),
        (c - 16.0, c - 13.0, c - 24.0, c - 25.0, 2.8, 1.4),
        (c + 1.0, c - 6.0, c + 17.0, c - 15.0, 4.6, 2.3),
        (c + 17.0, c - 15.0, c + 28.0, c - 11.0, 2.6, 1.3),
        (c + 15.0, c - 14.0, c + 23.0, c - 26.0, 2.8, 1.4),
        (c + 0.0, c - 14.0, c - 10.0, c - 29.0, 3.6, 1.5),
        (c + 1.0, c - 14.0, c + 11.0, c - 30.0, 3.6, 1.5),
        (c + 0.0, c - 16.0, c + 0.0, c - 34.0, 3.0, 1.4),
    ]

    hmap = {}
    for y in range(size):
        dy = y - c
        for x in range(size):
            dx = x - c
            if math.hypot(dx, dy) >= r_inner - 1.5:
                continue
            hv = -1.0
            # Subtle organic gnarl warp
            wx = x + (fbm(x * 0.14, y * 0.14) - 0.5) * 3.0
            wy = y + (fbm(x * 0.14 + 7.0, y * 0.14) - 0.5) * 2.5
            for ax, ay, bx, by, rb, rt in branches:
                d_seg, t_seg = dist_segment(wx, wy, ax, ay, bx, by)
                rad = rb + (rt - rb) * t_seg
                if d_seg <= rad:
                    bh = math.sqrt(max(0.0, 1.0 - (d_seg / rad) ** 2)) * (0.78 + 0.18 * (1.0 - t_seg))
                    if bh > hv:
                        hv = bh
            if hv > 0.0:
                hmap[(x, y)] = hv

    lx, ly, lz = -0.32, -0.60, 0.73
    for (x, y), hv in hmap.items():
        hl = hmap.get((x - 1, y), 0.0)
        hr = hmap.get((x + 1, y), 0.0)
        hu = hmap.get((x, y - 1), 0.0)
        hd = hmap.get((x, y + 1), 0.0)

        if hl == 0.0 or hr == 0.0 or hu == 0.0 or hd == 0.0:
            surf.set_at((x, y), INK)
            continue

        nx, ny, nz = (hl - hr) * 2.9, (hu - hd) * 2.9, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        ndotl = max(0.0, (nx * lx + ny * ly + nz * lz) * inv)
        bark = (fbm(x * 0.24, y * 0.10) - 0.5) * 0.26
        lum = 0.16 + ndotl * 0.62 + bark
        surf.set_at((x, y), pick_ramp(HORN_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # Pale bone-ivory & glowing ember leaf clusters blooming across the upper canopy (will of change!)
    rng = random.Random(909)
    leaf_clusters = [
        (c - 26, c - 11), (c - 22, c - 24), (c - 15, c - 17), (c - 9, c - 29),
        (c - 1, c - 34), (c + 9, c - 30), (c + 15, c - 18), (c + 22, c - 25),
        (c + 26, c - 12), (c - 11, c - 22), (c + 11, c - 22), (c, c - 24),
        (c - 5, c - 18), (c + 6, c - 19),
    ]
    for lx_c, ly_c in leaf_clusters:
        for _ in range(7):
            px_i = int(round(lx_c + rng.uniform(-6.5, 6.5)))
            py_i = int(round(ly_c + rng.uniform(-5.5, 5.5)))
            if math.hypot(px_i - c, py_i - c) >= r_inner - 3:
                continue
            # Tiny crisp leaf bud (2x2 or 3x2 pixel cluster with ink shadow beneath)
            col = rng.choice([BONE_LIGHT, IVORY_HI, EYE_MID, EYE_CORE])
            surf.set_at((px_i, py_i), col)
            if 0 <= px_i + 1 < size:
                surf.set_at((px_i + 1, py_i), BONE_MID if col == IVORY_HI else col)
            if 0 <= py_i + 1 < size:
                surf.set_at((px_i, py_i + 1), INK)

    blend_ember_glow(surf, c, c - 20, 30.0, intensity=0.45)
    return surf


# ---------------------------------------------------------------------------
# Crisp Pixel Roman Numeral Stencil (Oriented Radially Outward on Wheel)
# ---------------------------------------------------------------------------

ROMAN_GLYPHS = {
    "I": [
        "111",
        "010",
        "010",
        "010",
        "010",
        "010",
        "111",
    ],
    "V": [
        "10001",
        "10001",
        "10001",
        "10001",
        "01010",
        "01010",
        "00100",
    ],
    "X": [
        "10001",
        "10001",
        "01010",
        "00100",
        "01010",
        "10001",
        "10001",
    ],
}


def render_pixel_roman(text, px_scale=2):
    """Render bone-carved pixel Roman numeral with pitch ink outline."""
    cols = []
    for idx, ch in enumerate(text):
        g = ROMAN_GLYPHS[ch]
        if idx > 0:
            cols.append(["0"] * len(g))
        for x in range(len(g[0])):
            cols.append([g[y][x] for y in range(len(g))])
    gw = len(cols)
    gh = len(cols[0])
    pad = 2
    surf = pygame.Surface(((gw + pad * 2) * px_scale, (gh + pad * 2) * px_scale), pygame.SRCALPHA)

    # Ink outline pass
    for x in range(gw):
        for y in range(gh):
            if cols[x][y] == "1":
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        rx = (x + pad + ox) * px_scale
                        ry = (y + pad + oy) * px_scale
                        pygame.draw.rect(surf, INK, (rx, ry, px_scale, px_scale))
    # Carved ivory-bone fill pass
    for x in range(gw):
        for y in range(gh):
            if cols[x][y] == "1":
                col = IVORY_HI if y < 2 else (BONE_LIGHT if y < 5 else BONE_MID)
                rx = (x + pad) * px_scale
                ry = (y + pad) * px_scale
                pygame.draw.rect(surf, col, (rx, ry, px_scale, px_scale))
    return surf


# ---------------------------------------------------------------------------
# Asset 1: Full Human-Skin & Carved-Bone Turning Clock Wheel (480 -> 960px)
# ---------------------------------------------------------------------------

def forge_flesh_clock(out_path, scale=2):
    """Forge a monstrous 480x480 pixel-art stretched-skin & bone astronomical wheel,
    upscaled NEAREST to 960x960 matching boss_head_forge.py."""
    S = 480
    C = S * 0.5
    R_OUTER = 228.0
    R_BEZEL_IN = 208.0
    R_HUB = 44.0
    R_ORBIT = 142.0

    wheel = pygame.Surface((S, S), pygame.SRCALPHA)

    # 1. Main wheel body: jagged bone cog-teeth + cracked horn bezel + stretched human skin face + bone hub
    for y in range(S):
        dy = y - C
        for x in range(S):
            dx = x - C
            d = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)

            # 24 gnarled bone teeth protruding along the outer rim
            tooth_wave = math.cos(ang * 24.0)
            tooth_ext = max(0.0, tooth_wave - 0.52) * 14.0
            n_outer = (fbm(x * 0.08, y * 0.08) - 0.5) * 3.0
            r_edge = R_OUTER + tooth_ext + n_outer

            if d > r_edge:
                continue
            if d > r_edge - 1.8:
                wheel.set_at((x, y), INK)
                continue

            if d >= R_BEZEL_IN:
                # Cracked bone & twisted horn outer clock casing
                bt = (d - R_BEZEL_IN) / max(1.0, r_edge - R_BEZEL_IN)
                arch = math.sin(min(1.0, bt) * math.pi)
                ndotl = max(0.0, (-dx / max(1.0, d)) * 0.35 + (-dy / max(1.0, d)) * 0.65 + arch * 0.55)
                grain = (fbm(x * 0.14, y * 0.14) - 0.5) * 0.28
                crack = -0.26 if abs(value_noise(x * 0.18, y * 0.18) - 0.5) < 0.022 else 0.0
                lum = 0.14 + ndotl * 0.56 + arch * 0.22 + grain + crack
                if d < R_BEZEL_IN + 1.8:
                    wheel.set_at((x, y), INK)
                else:
                    wheel.set_at((x, y), pick_ramp(HORN_RAMP, lum, x, y, ink_hatch(x, y, lum)))

            elif d >= R_HUB:
                # Stretched, taut mummified human skin face pulled across the wheel
                rt = (d - R_HUB) / (R_BEZEL_IN - R_HUB)
                # Subtle convex drum tension + radial tendon stretch marks + bruised blotches
                drum = math.sin(rt * math.pi) * 0.22
                radial_sinew = math.sin(ang * 16.0 + fbm(x * 0.06, y * 0.06) * 2.8) * 0.09
                stain = (fbm(x * 0.075, y * 0.075) - 0.5) * 0.34
                fine = (fbm(x * 0.22, y * 0.22) - 0.5) * 0.15

                # Faint recessed chapter ring track around r = 196
                chapter_groove = -0.22 if abs(d - 196.0) < 1.8 else 0.0
                inner_groove = -0.18 if abs(d - 82.0) < 1.6 else 0.0

                # Top-left painterly key light across the skin drum
                ndotl = max(0.0, (-dx / max(1.0, R_BEZEL_IN)) * 0.32 + (-dy / max(1.0, R_BEZEL_IN)) * 0.45 + 0.58)
                # Bruised dark skin near the outer stitches and inner hub
                edge_bruise = -0.26 * (max(0.0, rt - 0.80) / 0.20) ** 1.5 - 0.22 * (max(0.0, 0.16 - rt) / 0.16) ** 1.5

                lum = 0.16 + ndotl * 0.46 + drum + radial_sinew + stain + fine + chapter_groove + inner_groove + edge_bruise
                wheel.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))

            else:
                # Central hollowed bone axle hub
                ht = d / R_HUB
                if d < 12.0:
                    wheel.set_at((x, y), INK if d < 9.5 else SHADOW_DEEP)
                elif d < 14.5 or d > R_HUB - 2.0:
                    wheel.set_at((x, y), INK)
                else:
                    arch = math.sin(((d - 14.0) / (R_HUB - 14.0)) * math.pi)
                    ndotl = max(0.0, (-dx / max(1.0, d)) * 0.4 + (-dy / max(1.0, d)) * 0.6 + arch * 0.5)
                    grain = (fbm(x * 0.18, y * 0.18) - 0.5) * 0.24
                    lum = 0.18 + ndotl * 0.58 + arch * 0.20 + grain
                    wheel.set_at((x, y), pick_ramp(HORN_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # 2. Surgical suture stitches binding the stretched human skin to the outer bone ring & inner hub
    for count, rad in ((48, R_BEZEL_IN - 4.0), (16, R_HUB + 4.5)):
        for i in range(count):
            ang = (i / count) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            for s in range(-4, 5):
                sx = int(round(C + ca * (rad + s * 0.9)))
                sy = int(round(C + sa * (rad + s * 0.9)))
                if 0 <= sx < S and 0 <= sy < S:
                    wheel.set_at((sx, sy), INK if abs(s) <= 2 else BRUISE_DK)

    # 3. Four gnarled, knotted sinew tendons radiating diagonally (two-pass: ink outline, then shaded flesh)
    tendon_dots = []
    for idx_d, deg in enumerate((45, 135, 225, 315)):
        ang = math.radians(deg)
        ca, sa = math.cos(ang), math.sin(ang)
        pa, pb = -sa, ca
        steps = 120
        for i in range(steps):
            ts = i / (steps - 1)
            r_cur = (R_HUB + 2.0) + ts * ((R_BEZEL_IN - 4.0) - (R_HUB + 2.0))
            wobble = math.sin(ts * math.pi * 3.0 + idx_d * 1.4) * 3.2 * math.sin(ts * math.pi)
            cx_s = C + ca * r_cur + pa * wobble
            cy_s = C + sa * r_cur + pb * wobble
            knot = math.sin(ts * 18.0 + idx_d) * 1.1
            rw = max(2.4, 5.4 - 1.6 * math.sin(ts * math.pi) + knot)
            tendon_dots.append((cx_s, cy_s, rw, ca, sa))

    for cx_s, cy_s, rw, _, _ in tendon_dots:
        ri = int(math.ceil(rw + 1.6))
        for y in range(max(0, int(cy_s - ri)), min(S, int(cy_s + ri) + 1)):
            for x in range(max(0, int(cx_s - ri)), min(S, int(cx_s + ri) + 1)):
                if math.hypot(x - cx_s, y - cy_s) <= rw + 1.3:
                    wheel.set_at((x, y), INK)

    for cx_s, cy_s, rw, ca, sa in tendon_dots:
        ri = int(math.ceil(rw))
        for y in range(max(0, int(cy_s - ri)), min(S, int(cy_s + ri) + 1)):
            for x in range(max(0, int(cx_s - ri)), min(S, int(cx_s + ri) + 1)):
                dx, dy = x - cx_s, y - cy_s
                d_pt = math.hypot(dx, dy)
                if d_pt <= rw:
                    nz = math.sqrt(max(0.0, 1.0 - (d_pt / rw) ** 2))
                    ndotl = max(0.0, (-dx / max(1.0, rw)) * 0.40 + (-dy / max(1.0, rw)) * 0.45 + nz * 0.65)
                    grain = (fbm(x * 0.22, y * 0.22) - 0.5) * 0.24
                    lum = 0.14 + ndotl * 0.56 + grain
                    wheel.set_at((x, y), pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # 4. Minor carved bone hour ticks at 1, 2, 4, 5, 7, 8, 10, 11 o'clock
    for hr in (1, 2, 4, 5, 7, 8, 10, 11):
        ang = math.radians(hr * 30.0 - 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ax, ay = C + ca * 184.0, C + sa * 184.0
        bx, by = C + ca * 204.0, C + sa * 204.0
        for y in range(int(min(ay, by)) - 4, int(max(ay, by)) + 5):
            for x in range(int(min(ax, bx)) - 4, int(max(ax, bx)) + 5):
                ds, _ = dist_segment(x, y, ax, ay, bx, by)
                if ds <= 2.6:
                    wheel.set_at((x, y), INK if ds > 1.5 else BONE_LIGHT)

    # 5. Four Sculpted Medallions inlaid at 12, 3, 6, 9 — rotated radially outward
    # so as the wheel turns counter-clockwise (0 -> -90 -> -180 -> -270), each arrives 100% UPRIGHT at top!
    med_specs = [
        ("XII", -90.0, 0.0,    forge_medallion_sun(112)),
        ("III",   0.0, -90.0,  forge_medallion_eclipse(112)),
        ("VI",   90.0, 180.0,  forge_medallion_hand(112)),
        ("IX",  180.0, 90.0,   forge_medallion_tree(112)),
    ]
    for numeral, pos_deg, rot_deg, med_surf in med_specs:
        # Rotate medallion cleanly using exact 90-degree nearest transforms (zero pixel blur!)
        rotated_med = pygame.transform.rotate(med_surf, rot_deg)
        rad = math.radians(pos_deg)
        mx = int(round(C + math.cos(rad) * R_ORBIT))
        my = int(round(C + math.sin(rad) * R_ORBIT))
        wheel.blit(rotated_med, rotated_med.get_rect(center=(mx, my)))

        # Carved bone Roman numeral outside each medallion (also rotated radially so upright at top!)
        num_surf = render_pixel_roman(numeral, px_scale=2)
        rot_num = pygame.transform.rotate(num_surf, rot_deg)
        nx = int(round(C + math.cos(rad) * 213.0))
        ny = int(round(C + math.sin(rad) * 213.0))
        wheel.blit(rot_num, rot_num.get_rect(center=(nx, ny)))

    # 6. Eerie ember pinprick eye inside the central axle hub (callback to Joulupukki!)
    for y in range(int(C - 6), int(C + 7)):
        for x in range(int(C - 6), int(C + 7)):
            d = math.hypot(x - C, y - C)
            if d <= 2.0:
                wheel.set_at((x, y), EYE_CORE)
            elif d <= 3.5:
                wheel.set_at((x, y), EYE_MID)
    blend_ember_glow(wheel, C, C, 15.0, intensity=0.55)

    # Upscale strictly NEAREST-NEIGHBOR to preserve crisp handmade Fear & Hunger pixels!
    final = pygame.transform.scale(wheel, (S * scale, S * scale))
    pygame.image.save(final, out_path)
    print(f"Forged {out_path} ({S * scale}x{S * scale}, native {S}x{S})")


# ---------------------------------------------------------------------------
# Asset 2: Stationary Carved Bone Pointer Spire (Top Zenith Marker)
# ---------------------------------------------------------------------------

def forge_bone_pointer(out_path, scale=2):
    """Forge a carved bone & stitched-leather zenith pointer pointing down at the active hour."""
    w, h = 44, 62
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w * 0.5

    for y in range(h):
        for x in range(w):
            # Ornate tapering bone fang/arrow pointing downward toward y = h - 4
            if y < 4 or y > h - 4:
                continue
            t = (y - 4) / (h - 8)
            if t < 0.28:
                # Top bone crown socket
                half_w = 13.0 * math.sin((t / 0.28) * math.pi * 0.8 + 0.35)
            else:
                # Long tapering carved bone spear tip
                st = (t - 0.28) / 0.72
                half_w = max(0.6, 8.5 * ((1.0 - st) ** 0.82))
            dx = abs(x - cx)
            if dx > half_w + 1.4:
                continue
            if dx > half_w:
                surf.set_at((x, y), INK)
                continue
            nx = (x - cx) / max(1.0, half_w)
            nz = math.sqrt(max(0.0, 1.0 - nx * nx))
            ndotl = max(0.0, -nx * 0.45 + nz * 0.75)
            grain = (fbm(x * 0.22, y * 0.22) - 0.5) * 0.22
            lum = 0.20 + ndotl * 0.65 + grain
            surf.set_at((x, y), pick_ramp(HORN_RAMP, lum, x, y, ink_hatch(x, y, lum)))

    # Glowing ember pinprick set into the bone pointer crown
    ex, ey = int(cx), 14
    for y in range(ey - 5, ey + 6):
        for x in range(ex - 5, ex + 6):
            d = math.hypot(x - ex, y - ey)
            if d <= 1.6:
                surf.set_at((x, y), EYE_CORE)
            elif d <= 2.8:
                surf.set_at((x, y), EYE_MID)
    blend_ember_glow(surf, ex, ey, 8.0, intensity=0.50)

    final = pygame.transform.scale(surf, (w * scale, h * scale))
    pygame.image.save(final, out_path)
    print(f"Forged {out_path} ({w * scale}x{h * scale})")


# ---------------------------------------------------------------------------
# Asset 3: Fullscreen Pixel-Art Parchment Matching Lady's Note (letter_forge.py)
# ---------------------------------------------------------------------------

def _fill_rect_surf(surf, x0, y0, x1, y1, col):
    w, h = surf.get_size()
    for y in range(max(0, int(y0)), min(h, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(w, int(x1) + 1)):
            surf.set_at((x, y), col)


def _fill_ellipse_surf(surf, cx, cy, rx, ry, col):
    w, h = surf.get_size()
    for y in range(max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))):
            if rx > 0 and ry > 0:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    surf.set_at((x, y), col)


def forge_fullscreen_letter_parchment(out_path, scale=4):
    """Forge a widescreen 304x168 -> 1216x672 pixel-art parchment letter
    in the exact style of Lady's pre-battle note (tools/letter_forge.py)."""
    w, h = 304, 168
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rng = random.Random(1768)

    # Irregular deckled pixel edges (identical algorithm to letter_forge.py)
    top_edge = [2 + rng.randint(0, 1) for _ in range(w)]
    bot_edge = [h - 3 - rng.randint(0, 1) for _ in range(w)]
    left_edge = [2 + rng.randint(0, 1) for _ in range(h)]
    right_edge = [w - 3 - rng.randint(0, 1) for _ in range(h)]

    for i in range(1, w - 1):
        if i % 7 == 0:
            top_edge[i] = min(top_edge[i - 1], top_edge[i])
            bot_edge[i] = max(bot_edge[i - 1], bot_edge[i])

    # Organic antique age-stain blobs around corners and margins
    stains = [
        (22, 24, 34, 24),
        (282, 22, 32, 28),
        (24, 146, 38, 24),
        (276, 148, 36, 22),
        (16, 86, 20, 32),
        (288, 82, 22, 28),
        (152, 10, 34, 14),
    ]

    for y in range(h):
        for x in range(w):
            if y < top_edge[x] or y > bot_edge[x] or x < left_edge[y] or x > right_edge[y]:
                continue
            if (
                y == top_edge[x]
                or y == bot_edge[x]
                or x == left_edge[y]
                or x == right_edge[y]
            ):
                surf.set_at((x, y), OUTLINE)
                continue

            bayer = BAYER_4X4[y % 4][x % 4] / 16.0
            edge_dist = min(x - left_edge[y], right_edge[y] - x, y - top_edge[x], bot_edge[x] - y)

            stain = 0.0
            for sx, sy, srx, sry in stains:
                d = math.hypot((x - sx) / srx, (y - sy) / sry)
                if d < 1.0:
                    stain = max(stain, 1.0 - d)

            if edge_dist <= 2:
                col = PAPER_DARK if bayer < 0.65 else PAPER_AGE
            elif edge_dist <= 7 or stain > 0.48:
                col = PAPER_AGE if bayer < 0.55 else PAPER_MID
            elif edge_dist <= 13 or stain > 0.22:
                col = PAPER_MID if bayer < 0.45 else PAPER_MAIN
            else:
                col = PAPER_HI if bayer < 0.25 else PAPER_MAIN

            surf.set_at((x, y), col)

    # Fold creases (folded letter in thirds horizontally + center vertical fold)
    for fy in (56, 112):
        for x in range(left_edge[fy] + 2, right_edge[fy] - 1):
            if (x + fy) % 3 != 0:
                surf.set_at((x, fy), CREASE_DARK)
            surf.set_at((x, fy + 1), CREASE_HI)

    fx = w // 2
    for y in range(top_edge[fx] + 2, bot_edge[fx] - 1):
        if y % 3 != 0:
            surf.set_at((fx, y), CREASE_DARK)
        surf.set_at((fx + 1, y), CREASE_HI)

    # Faint embossed guild crest at top-left (matching letter_forge.py)
    cx, cy = 34, 21
    for y in range(cy - 10, cy + 11):
        for x in range(cx - 10, cx + 11):
            d = math.hypot(x - cx, y - cy)
            if 7.5 <= d <= 9.2:
                surf.set_at((x, y), CREASE_DARK if y < cy else CREASE_HI)
            elif 4.5 <= d <= 5.8:
                surf.set_at((x, y), CREASE_HI if y < cy else CREASE_DARK)
    _fill_rect_surf(surf, cx - 2, cy - 2, cx + 2, cy + 2, CREASE_DARK)

    # Faint ruled pixel ink guide lines across the writing body
    for ly in range(44, 134, 10):
        for x in range(20, w - 20):
            if x % 2 == 0 and surf.get_at((x, ly))[3] > 0:
                r, g, b, a = surf.get_at((x, ly))
                surf.set_at((x, ly), (max(0, r - 13), max(0, g - 13), max(0, b - 11), a))

    # Bottom-right heavy pixel red wax seal (identical palette & pixel craft to letter_forge.py)
    wx, wy = 274, 141
    _fill_ellipse_surf(surf, wx + 1, wy + 2, 13.0, 12.0, (124, 98, 68, 255))
    _fill_ellipse_surf(surf, wx, wy, 12.5, 11.5, WAX_OUT)
    _fill_ellipse_surf(surf, wx + 3, wy + 2, 9.5, 9.0, WAX_OUT)
    _fill_ellipse_surf(surf, wx, wy, 11.2, 10.2, WAX_DARK)
    _fill_ellipse_surf(surf, wx + 2, wy + 1, 8.6, 8.0, WAX_DARK)
    _fill_ellipse_surf(surf, wx - 1, wy - 1, 9.6, 8.8, WAX_MID)
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        sx = int(round(wx - 1 + math.cos(rad) * 6.2))
        sy = int(round(wy - 1 + math.sin(rad) * 5.7))
        if 0 <= sx < w and 0 <= sy < h:
            surf.set_at((sx, sy), WAX_HI if deg > 180 else WAX_DARK)
    _fill_ellipse_surf(surf, wx - 1, wy - 1, 3.2, 3.2, WAX_DARK)
    surf.set_at((wx - 2, wy - 2), WAX_HI)
    surf.set_at((wx - 1, wy - 2), WAX_HI)

    # Tiny authentic ink blots
    for ix, iy in ((28, 36), (276, 42), (34, 140), (242, 134)):
        surf.set_at((ix, iy), (54, 38, 28, 255))

    final = pygame.transform.scale(surf, (w * scale, h * scale))
    pygame.image.save(final, out_path)
    print(f"Forged {out_path} ({w * scale}x{h * scale}, native {w}x{h})")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((32, 32))
    os.makedirs(ASSETS_DIR, exist_ok=True)
    forge_flesh_clock(os.path.join(ASSETS_DIR, "prologue_flesh_clock.png"), scale=2)
    forge_bone_pointer(os.path.join(ASSETS_DIR, "prologue_bone_pointer.png"), scale=2)
    forge_fullscreen_letter_parchment(os.path.join(ASSETS_DIR, "prologue_letter_parchment.png"), scale=4)
    pygame.quit()
