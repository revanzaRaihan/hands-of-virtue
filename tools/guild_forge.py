import os
import sys
import json
import math
import random
from PIL import Image, ImageDraw

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]

INK = (8, 5, 8, 255)

PLASTER_RAMP = [
    (8, 5, 8, 255),
    (18, 10, 15, 255),
    (34, 19, 22, 255),
    (56, 36, 32, 255),
    (84, 58, 46, 255),
    (118, 90, 68, 255),
    (156, 128, 96, 255),
]

WOOD_RAMP = [
    (8, 5, 8, 255),
    (18, 10, 13, 255),
    (34, 18, 18, 255),
    (56, 32, 24, 255),
    (84, 50, 34, 255),
    (118, 76, 48, 255),
    (158, 112, 70, 255),
    (196, 154, 104, 255),
]

PAPER_RAMP = [
    (22, 13, 15, 255),
    (64, 42, 34, 255),
    (118, 88, 64, 255),
    (168, 140, 104, 255),
    (216, 194, 152, 255),
]

IRON_RAMP = [
    (8, 6, 9, 255),
    (22, 18, 24, 255),
    (46, 42, 48, 255),
    (82, 76, 78, 255),
    (132, 124, 116, 255),
]

SIL_RAMP = [
    (8, 5, 9, 255),
    (18, 10, 14, 255),
    (36, 18, 20, 255),
    (72, 38, 28, 255),
    (124, 70, 40, 255),
    (186, 122, 64, 255),
]

FLAME_CORE = (255, 248, 212, 255)
FLAME_MID  = (246, 178, 72, 255)
FLAME_OUT  = (186, 76, 30, 255)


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
        value_noise(x, y) * 0.54
        + value_noise(x * 2.13, y * 2.13) * 0.30
        + value_noise(x * 4.27, y * 4.27) * 0.16
    )


def pick_ramp(ramp, val, x, y, hatch=0.0):
    v = val - hatch
    idx_f = max(0.0, min(len(ramp) - 1.001, v * (len(ramp) - 1)))
    i = int(idx_f)
    frac = idx_f - i
    bayer = BAYER_4X4[y & 3][x & 3] / 16.0
    return ramp[min(len(ramp) - 1, i + (1 if frac > bayer else 0))]


def ink_hatch(x, y, lum):
    h = 0.0
    if 0.12 < lum < 0.44 and (x + y * 2) % 5 == 0:
        h += 0.10
    if 0.06 < lum < 0.28 and (x * 2 - y) % 6 == 0:
        h += 0.12
    return h


def draw_3d_wood_plank(px, w, h, x0, y0, x1, y1, vertical=False, base_lum=0.36):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(w - 1, int(x1)), min(h - 1, int(y1))
    rw, rh = max(1, x1 - x0), max(1, y1 - y0)

    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if x == x0 or x == x1 or y == y0 or y == y1:
                px[x, y] = INK
                continue
            if vertical:
                u = (x - x0) / float(rw)
                bevel = math.sin(u * math.pi) * 0.18 + (0.5 - u) * 0.12
                grain = (fbm(x * 0.28, y * 0.03) - 0.5) * 0.32
                knot = -0.18 if abs(value_noise(x * 0.12, y * 0.04) - 0.5) < 0.02 else 0.0
            else:
                v = (y - y0) / float(rh)
                bevel = math.sin(v * math.pi) * 0.16 + (0.5 - v) * 0.18
                grain = (fbm(x * 0.03, y * 0.28) - 0.5) * 0.32
                knot = -0.18 if abs(value_noise(x * 0.04, y * 0.12) - 0.5) < 0.02 else 0.0
            lum = base_lum + bevel + grain + knot
            px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))


def draw_3d_bottle(px, w, h, cx, base_y, bw, bh, tint_ramp):
    neck_h = max(7, bh // 3)
    body_h = bh - neck_h
    body_cy = base_y - body_h * 0.5
    ry = body_h * 0.52

    for y in range(max(0, base_y - 3), min(h, base_y + 3)):
        for x in range(max(0, cx - bw - 2), min(w, cx + bw + 4)):
            if ((x - (cx + 1)) / (bw + 2.0)) ** 2 + ((y - base_y) / 2.5) ** 2 <= 1.0:
                px[x, y] = INK

    for y in range(max(0, int(base_y - body_h - 1)), min(h, int(base_y + 1))):
        dy = (y - body_cy) / max(1.0, ry)
        for x in range(max(0, int(cx - bw - 1)), min(w, int(cx + bw + 2))):
            dx = (x - cx) / max(1.0, float(bw))
            d2 = dx * dx + dy * dy
            if d2 > 1.0:
                if d2 <= 1.28:
                    px[x, y] = INK
                continue
            nz = math.sqrt(max(0.0, 1.0 - d2))
            ndotl = max(0.0, -dx * 0.45 - dy * 0.55 + nz * 0.70)
            spec = max(0.0, (-dx * 0.65 - dy * 0.65 + nz * 0.40)) ** 5.0
            rim = ((1.0 - nz) ** 2.0) * 0.35
            liquid_line = 0.08 if dy > -0.15 else -0.12
            grain = (fbm(x * 0.25, y * 0.25) - 0.5) * 0.14
            lum = 0.12 + ndotl * 0.55 + spec * 0.85 + rim + liquid_line + grain
            px[x, y] = pick_ramp(tint_ramp, lum, x, y, ink_hatch(x, y, lum) * 0.6)

    nw = max(2, bw // 3)
    for y in range(max(0, base_y - bh), min(h, base_y - body_h + 3)):
        for x in range(max(0, cx - nw - 1), min(w, cx + nw + 2)):
            if x == cx - nw - 1 or x == cx + nw + 1:
                px[x, y] = INK
                continue
            dx = (x - cx) / max(1.0, float(nw))
            nz = math.sqrt(max(0.0, 1.0 - dx * dx))
            lum = 0.18 + max(0.0, -dx * 0.5 + nz * 0.7) * 0.65
            px[x, y] = pick_ramp(tint_ramp, lum, x, y)

    draw_3d_wood_plank(px, w, h, cx - nw, base_y - bh - 5, cx + nw, base_y - bh, vertical=True, base_lum=0.52)


def draw_3d_barrel(px, w, h, cx, cy, rx, ry):
    for y in range(max(0, cy - ry - 2), min(h, cy + ry + 3)):
        for x in range(max(0, cx - rx - 2), min(w, cx + rx + 3)):
            dx = (x - cx) / float(rx)
            dy = (y - cy) / float(ry)
            d2 = dx * dx + dy * dy
            if d2 > 1.0:
                if d2 <= 1.20:
                    px[x, y] = INK
                continue

            d = math.sqrt(d2)
            if d > 0.86:
                nz = math.sqrt(max(0.0, 1.0 - ((d - 0.86) / 0.14) ** 2))
                lum = 0.16 + max(0.0, -dx * 0.4 - dy * 0.6 + nz * 0.6) * 0.65
                px[x, y] = pick_ramp(IRON_RAMP, lum, x, y)
                continue

            lip_shadow = max(0.0, (0.86 - d) * 1.4)
            top_ao = max(0.0, -dy) * 0.25 if d > 0.62 else 0.0
            stave_gap = -0.35 if ((y - cy) % 7 == 0) else 0.0
            grain = (fbm(x * 0.08, y * 0.35) - 0.5) * 0.26
            lum = 0.38 - top_ao + min(0.14, lip_shadow * 0.18) + stave_gap + grain - dy * 0.10
            px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))

    tx, ty = cx, cy + 4
    for y in range(ty - 4, ty + 6):
        for x in range(tx - 4, tx + 5):
            d = math.hypot(x - tx, y - ty)
            if d <= 4.2:
                if d > 3.2:
                    px[x, y] = INK
                else:
                    lum = 0.30 + max(0.0, (-(x - tx) - (y - ty)) / 5.0) * 0.65
                    px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y)


def add_dithered_glow(px, w, h, cx, cy, radius, rgb, max_alpha=0.45):
    x0 = max(0, int(cx - radius))
    x1 = min(w - 1, int(cx + radius))
    y0 = max(0, int(cy - radius))
    y1 = min(h - 1, int(cy + radius))
    r2 = radius * radius
    for y in range(y0, y1 + 1):
        dy2 = (y - cy) ** 2
        for x in range(x0, x1 + 1):
            d2 = (x - cx) ** 2 + dy2
            if d2 < r2:
                t = max(0.0, 1.0 - math.sqrt(d2) / radius)
                a = (t ** 2.1) * max_alpha
                r, g, b, al = px[x, y]
                if al > 0:
                    px[x, y] = (
                        min(255, int(r + rgb[0] * a)),
                        min(255, int(g + rgb[1] * a)),
                        min(255, int(b + rgb[2] * a)),
                        al,
                    )


def generate_guild_bg(out_path, scale=2):
    w, h = 680, 380
    img = Image.new("RGBA", (w, h), INK)
    px = img.load()

    bw_l, bw_r = 124, 556
    bw_t, bw_b = 68, 286
    vx = w * 0.5

    for y in range(h):
        for x in range(w):
            if bw_l <= x <= bw_r and bw_t <= y <= bw_b:
                dist_c = math.hypot((x - vx) / 260.0, (y - 165.0) / 145.0)
                mottle = (fbm(x * 0.028, y * 0.028) - 0.5) * 0.34
                fine = (fbm(x * 0.16, y * 0.16) - 0.5) * 0.14
                crack = -0.30 if abs(value_noise(x * 0.06, y * 0.06) - 0.5) < 0.011 else 0.0
                if y > 214:
                    plank_seam = -0.35 if ((x - bw_l) % 18 == 0) else 0.0
                    grain = (fbm(x * 0.24, y * 0.03) - 0.5) * 0.26
                    lum = 0.24 + max(0.0, 1.0 - dist_c) * 0.24 + grain + plank_seam
                    px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))
                else:
                    lum = 0.16 + max(0.0, 1.0 - dist_c) * 0.44 + mottle + fine + crack
                    lum -= max(0.0, 0.22 - (y - bw_t) / 146.0) * 0.85
                    px[x, y] = pick_ramp(PLASTER_RAMP, lum, x, y, ink_hatch(x, y, lum))

            elif y < bw_t and (x - bw_l) * bw_t > (y - bw_t) * bw_l and (x - bw_r) * bw_t < (y - bw_t) * (bw_r - w):
                t = y / float(bw_t)
                grain = (fbm(x * 0.04, y * 0.16) - 0.5) * 0.22
                lum = 0.06 + t * 0.18 + grain
                px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))

            elif y > bw_b:
                t = (y - bw_b) / float(h - bw_b)
                seam = -0.30 if ((y - bw_b) % 12 == 0) else 0.0
                grain = (fbm(x * 0.04, y * 0.22) - 0.5) * 0.24
                lum = 0.22 - t * 0.12 + grain + seam
                px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))

            else:
                t = (x / float(bw_l)) if x < bw_l else ((w - x) / float(w - bw_r))
                mottle = (fbm(x * 0.035, y * 0.035) - 0.5) * 0.30
                crack = -0.28 if abs(value_noise(x * 0.06, y * 0.06) - 0.5) < 0.011 else 0.0
                lum = 0.06 + (t ** 1.25) * 0.36 + mottle + crack
                px[x, y] = pick_ramp(PLASTER_RAMP, lum, x, y, ink_hatch(x, y, lum))

    draw = ImageDraw.Draw(img, "RGBA")
    for rx in range(20, w, 92):
        bx = int(bw_l + (rx / float(w)) * (bw_r - bw_l))
        draw.polygon([(rx - 10, 0), (rx + 10, 0), (bx + 5, bw_t), (bx - 5, bw_t)], fill=WOOD_RAMP[1], outline=INK)
        draw.line([(rx - 7, 0), (bx - 3, bw_t)], fill=WOOD_RAMP[3], width=2)

    draw_3d_wood_plank(px, w, h, bw_l - 8, bw_t - 6, bw_l + 8, bw_b + 8, vertical=True, base_lum=0.34)
    draw_3d_wood_plank(px, w, h, bw_r - 8, bw_t - 6, bw_r + 8, bw_b + 8, vertical=True, base_lum=0.34)
    draw_3d_wood_plank(px, w, h, bw_l - 8, bw_t - 8, bw_r + 8, bw_t + 6, vertical=False, base_lum=0.34)

    win_pts = [(26, 76), (102, 102), (102, 224), (26, 250)]
    draw.polygon(win_pts, fill=(14, 18, 28, 255), outline=INK)
    for y in range(76, 250):
        for x in range(26, 102):
            if px[x, y] == (14, 18, 28, 255):
                c = (fbm(x * 0.08, y * 0.08) - 0.5) * 26
                d_moon = math.hypot(x - 68, y - 128)
                if d_moon < 14.0:
                    m_lum = 0.72 + (1.0 - d_moon / 14.0) * 0.25 - (fbm(x * 0.22, y * 0.22) - 0.5) * 0.28
                    px[x, y] = pick_ramp(PAPER_RAMP, m_lum, x, y)
                else:
                    px[x, y] = (max(8, int(18 + c)), max(10, int(22 + c)), max(16, int(34 + c)), 255)
    draw.line([(64, 89), (64, 237)], fill=INK, width=4)
    draw.line([(26, 163), (102, 163)], fill=INK, width=4)
    draw.polygon(win_pts, outline=WOOD_RAMP[3], width=3)

    brd_pts = [(578, 102), (654, 76), (654, 210), (578, 216)]
    draw.polygon(brd_pts, fill=WOOD_RAMP[1], outline=INK)
    draw.polygon([(584, 108), (646, 86), (646, 202), (584, 208)], fill=WOOD_RAMP[3], outline=INK)
    for nx, ny, nw, nh in ((592, 116, 20, 26), (618, 102, 22, 28), (596, 152, 24, 24), (622, 142, 20, 28)):
        pts = [(nx, ny), (nx + nw, ny - 6), (nx + nw, ny + nh - 6), (nx, ny + nh)]
        draw.polygon(pts, fill=PAPER_RAMP[3], outline=INK)
        draw.ellipse([nx + nw // 2 - 2, ny - 1, nx + nw // 2 + 2, ny + 3], fill=(142, 30, 28, 255))

    alc_l, alc_r = 208, 472
    alc_t, alc_b = 88, 252
    draw.pieslice([alc_l, alc_t - 32, alc_r, alc_t + 82], 180, 360, fill=(10, 6, 9, 255), outline=WOOD_RAMP[4], width=4)
    draw.rectangle([alc_l, alc_t + 25, alc_r, alc_b], fill=(12, 7, 10, 255), outline=INK, width=2)

    for y in range(alc_t + 26, alc_b):
        for x in range(alc_l + 2, alc_r - 2):
            grain = (fbm(x * 0.18, y * 0.04) - 0.5) * 0.16
            seam = -0.18 if ((x - alc_l) % 16 == 0) else 0.0
            lum = 0.12 + grain + seam
            px[x, y] = pick_ramp(WOOD_RAMP, lum, x, y, ink_hatch(x, y, lum))

    draw_3d_wood_plank(px, w, h, alc_l + 2, 148, alc_r - 2, 157, vertical=False, base_lum=0.44)
    draw_3d_wood_plank(px, w, h, alc_l + 2, 198, alc_r - 2, 207, vertical=False, base_lum=0.42)

    bottle_ramps = [
        [INK, (14, 26, 18, 255), (34, 68, 44, 255), (78, 126, 82, 255), (156, 196, 146, 255)],
        [INK, (32, 10, 14, 255), (86, 24, 28, 255), (146, 56, 50, 255), (222, 142, 118, 255)],
        [INK, (34, 20, 10, 255), (96, 62, 24, 255), (168, 118, 48, 255), (238, 204, 124, 255)],
        [INK, (14, 20, 34, 255), (38, 58, 88, 255), (88, 122, 158, 255), (182, 206, 224, 255)],
        [INK, (28, 12, 32, 255), (72, 34, 78, 255), (128, 72, 134, 255), (206, 158, 204, 255)],
    ]
    rng = random.Random(42)
    for i, bx in enumerate(range(alc_l + 24, alc_r - 20, 28)):
        draw_3d_bottle(px, w, h, bx, 148, rng.randint(6, 9), rng.randint(23, 32), bottle_ramps[i % len(bottle_ramps)])

    for bx in (alc_l + 30, alc_l + 74, alc_r - 30, alc_r - 74):
        draw_3d_barrel(px, w, h, bx, 178, 18, 18)

    add_dithered_glow(px, w, h, 192, 112, 140, (242, 156, 62), max_alpha=0.34)
    add_dithered_glow(px, w, h, 488, 112, 140, (242, 156, 62), max_alpha=0.34)
    add_dithered_glow(px, w, h, 72, 165, 118, (148, 176, 196), max_alpha=0.26)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_guild_mid(out_path, scale=2):
    w, h = 680, 380
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    draw = ImageDraw.Draw(img, "RGBA")

    for tx, ty in ((192, 126), (488, 126)):
        for sy in range(ty - 48, ty - 4):
            for sx in range(tx - 10, tx + 11):
                d = math.hypot((sx - tx) / 9.0, (sy - (ty - 24)) / 24.0)
                if d < 1.0:
                    a = int(((1.0 - d) ** 1.8) * 95)
                    px[sx, sy] = (10, 7, 10, a)

        draw.rectangle([tx - 4, ty - 4, tx + 4, ty + 18], fill=IRON_RAMP[1], outline=INK)
        draw.rectangle([tx - 2, ty - 2, tx + 2, ty + 16], fill=IRON_RAMP[2])
        draw.point((tx, ty), fill=IRON_RAMP[4])
        draw.point((tx, ty + 14), fill=IRON_RAMP[4])

        draw.rectangle([tx - 6, ty + 2, tx + 6, ty + 7], fill=IRON_RAMP[2], outline=INK)
        draw.line([(tx - 5, ty + 3), (tx + 5, ty + 3)], fill=IRON_RAMP[4], width=1)

        draw.polygon([(tx - 4, ty - 14), (tx + 4, ty - 14), (tx + 2, ty + 22), (tx - 2, ty + 22)], fill=WOOD_RAMP[2], outline=INK)
        draw.line([(tx - 2, ty - 13), (tx - 1, ty + 20)], fill=WOOD_RAMP[4], width=1)

        draw.rounded_rectangle([tx - 6, ty - 20, tx + 6, ty - 11], radius=2, fill=WOOD_RAMP[1], outline=INK)
        draw.line([(tx - 4, ty - 18), (tx + 4, ty - 18)], fill=FLAME_OUT, width=2)
        draw.line([(tx - 3, ty - 16), (tx + 3, ty - 16)], fill=FLAME_MID, width=1)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_torch_sheet(out_sheet, out_meta, scale=2):
    fw, fh = 28, 36
    frames = 6
    sheet = Image.new("RGBA", (fw * frames, fh), (0, 0, 0, 0))

    for f in range(frames):
        frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        px = frame.load()
        phase = (f / float(frames)) * math.tau
        cx = fw * 0.5
        base_y = fh - 5

        for y in range(2, fh - 2):
            t = max(0.0, (base_y - y) / 26.0)
            if t > 1.0:
                continue
            sway = math.sin(phase + t * 5.2) * (2.6 * t) + math.cos(phase * 2.0 + t * 3.0) * (1.1 * t)
            half_w = 6.2 * ((1.0 - t) ** 0.72) * (0.88 + 0.16 * math.sin(phase + t * 4.0))
            if half_w < 0.6:
                continue

            for x in range(2, fw - 2):
                dx = (x - (cx + sway)) / half_w
                d = abs(dx)
                if d > 1.0:
                    continue
                heat = (1.0 - d * d) * (1.0 - t * 0.65)
                bayer = BAYER_4X4[y & 3][x & 3] / 16.0
                if heat > 0.62 + bayer * 0.12:
                    px[x, y] = FLAME_CORE
                elif heat > 0.34 + bayer * 0.14:
                    px[x, y] = FLAME_MID
                elif heat > 0.12 + bayer * 0.12:
                    px[x, y] = FLAME_OUT

        spark_y1 = int(base_y - 12 - ((f * 4) % 18))
        spark_x1 = int(cx + math.sin(phase) * 4.5)
        spark_y2 = int(base_y - 16 - (((f + 3) * 4) % 16))
        spark_x2 = int(cx - math.cos(phase) * 5.0)
        if 1 <= spark_x1 < fw - 1 and 1 <= spark_y1 < fh - 1:
            px[spark_x1, spark_y1] = FLAME_CORE
        if 1 <= spark_x2 < fw - 1 and 1 <= spark_y2 < fh - 1:
            px[spark_x2, spark_y2] = FLAME_MID

        sheet.paste(frame, (f * fw, 0))

    sheet = sheet.resize((fw * frames * scale, fh * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "frames": frames,
            "fps": 9,
        }, fp, indent=2)


def generate_guild_fg(out_path, scale=2):
    w, h = 680, 380
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    draw = ImageDraw.Draw(img, "RGBA")

    top_y = 266
    draw_3d_wood_plank(px, w, h, 0, top_y + 20, w - 1, h - 1, vertical=True, base_lum=0.20)
    for x in range(28, w - 36, 68):
        draw_3d_wood_plank(px, w, h, x, top_y + 30, x + 52, h - 12, vertical=True, base_lum=0.30)

    draw_3d_wood_plank(px, w, h, 14, top_y, w - 15, top_y + 20, vertical=False, base_lum=0.48)

    lx, ly = 224, top_y + 2
    draw.polygon([(lx, ly + 8), (lx + 54, ly + 8), (lx + 50, ly - 6), (lx + 4, ly - 6)], fill=(72, 32, 24, 255), outline=INK)
    draw.polygon([(lx + 4, ly + 5), (lx + 50, ly + 5), (lx + 47, ly - 5), (lx + 7, ly - 5)], fill=PAPER_RAMP[4], outline=INK)
    draw.line([(lx + 27, ly - 5), (lx + 27, ly + 5)], fill=INK, width=2)
    draw.ellipse([lx + 58, ly - 2, lx + 68, ly + 7], fill=IRON_RAMP[1], outline=INK)
    draw.line([(lx + 63, ly), (lx + 76, ly - 18)], fill=PAPER_RAMP[4], width=2)

    cx, cy = 432, top_y - 18
    draw.ellipse([cx - 10, top_y + 1, cx + 10, top_y + 9], fill=WOOD_RAMP[5], outline=INK)
    draw.rectangle([cx - 4, cy + 8, cx + 4, top_y + 5], fill=PAPER_RAMP[4], outline=INK)
    draw.ellipse([cx - 3, cy - 2, cx + 3, cy + 8], fill=FLAME_MID)
    draw.ellipse([cx - 1, cy + 2, cx + 1, cy + 6], fill=FLAME_CORE)

    mx, my = 466, top_y - 14
    draw_3d_wood_plank(px, w, h, mx, my, mx + 18, top_y + 7, vertical=True, base_lum=0.48)
    draw.line([mx + 1, my + 6, mx + 17, my + 6], fill=IRON_RAMP[3], width=2)
    draw.line([mx + 1, top_y + 1, mx + 17, top_y + 1], fill=IRON_RAMP[3], width=2)
    draw.arc([mx + 14, my + 4, mx + 24, my + 16], -90, 90, fill=WOOD_RAMP[3], width=3)

    draw_3d_wood_plank(px, w, h, 0, 0, 26, h - 1, vertical=True, base_lum=0.14)
    draw_3d_wood_plank(px, w, h, w - 27, 0, w - 1, h - 1, vertical=True, base_lum=0.14)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def draw_painterly_patron(px, w, h, cx, cy, facing, drink_phase, rim_side):
    head_tilt = -2 if drink_phase == 2 else (2 if drink_phase == 0 else 0)
    hy = cy - 44 + head_tilt

    chair_x = cx - facing * 24
    for y in range(max(0, cy - 36), min(h, cy + 24)):
        for x in range(max(0, chair_x - 3), min(w, chair_x + 4)):
            px[x, y] = INK

    for y in range(max(0, hy - 22), min(h, cy + 26)):
        for x in range(max(0, cx - 28), min(w, cx + 28)):
            d_torso = math.hypot((x - cx) / 21.0, (y - (cy - 6)) / 28.0)
            d_head = math.hypot((x - (cx + facing * 2)) / 15.5, (y - hy) / 16.5)
            d = max(0.0, min(d_torso, d_head) + (fbm(x * 0.10, y * 0.10) - 0.5) * 0.12)
            if d > 1.0:
                continue
            if d > 0.91:
                px[x, y] = INK
                continue
            edge_dir = (x - cx) * rim_side / 20.0
            rim = max(0.0, edge_dir) ** 1.5 * (d ** 1.4)
            lum = 0.06 + rim * 0.78 + (fbm(x * 0.18, y * 0.09) - 0.5) * 0.14
            px[x, y] = pick_ramp(SIL_RAMP, lum, x, y, ink_hatch(x, y, lum))

    if drink_phase == 0:
        arm_x, arm_y = cx + facing * 28, cy + 4
    elif drink_phase == 1:
        arm_x, arm_y = cx + facing * 24, cy - 18
    elif drink_phase == 2:
        arm_x, arm_y = cx + facing * 18, cy - 34
    else:
        arm_x, arm_y = cx + facing * 26, cy - 12

    img_tmp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(img_tmp)
    d2.line([(cx + facing * 10, cy - 14), (arm_x, arm_y)], fill=SIL_RAMP[1], width=8)
    d2.rectangle([arm_x - 6, arm_y - 10, arm_x + 6, arm_y + 6], fill=SIL_RAMP[2], outline=INK)
    d2.line([(arm_x - 5, arm_y - 9), (arm_x + 5, arm_y - 9)], fill=SIL_RAMP[5], width=2)
    tp = img_tmp.load()
    for y in range(h):
        for x in range(w):
            if tp[x, y][3] > 0:
                px[x, y] = tp[x, y]


def draw_patrons_frame(side, f):
    fw, fh = 168, 144
    img = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    px = img.load()

    cycle_a = [0, 0, 1, 2, 2, 3][f % 6]
    cycle_b = [2, 3, 0, 0, 1, 2][f % 6]

    if side == "left":
        draw_painterly_patron(px, fw, fh, 44, 96, facing=1, drink_phase=cycle_a, rim_side=1)
        draw_painterly_patron(px, fw, fh, 120, 100, facing=-1, drink_phase=cycle_b, rim_side=1)
        draw_3d_wood_plank(px, fw, fh, 54, 104, 110, 113, vertical=False, base_lum=0.30)
        draw_3d_wood_plank(px, fw, fh, 76, 113, 88, 143, vertical=True, base_lum=0.18)
    else:
        draw_painterly_patron(px, fw, fh, 48, 100, facing=1, drink_phase=cycle_b, rim_side=-1)
        draw_painterly_patron(px, fw, fh, 124, 96, facing=-1, drink_phase=cycle_a, rim_side=-1)
        draw_3d_wood_plank(px, fw, fh, 58, 104, 114, 113, vertical=False, base_lum=0.30)
        draw_3d_wood_plank(px, fw, fh, 80, 113, 92, 143, vertical=True, base_lum=0.18)

    return img


def generate_patrons_sheet(out_sheet, out_meta, scale=2):
    sides = ["left", "right"]
    frames = 6
    fw, fh = 168, 144

    sheet = Image.new("RGBA", (fw * frames, fh * len(sides)), (0, 0, 0, 0))
    meta_sides = {}

    for row, side in enumerate(sides):
        for f in range(frames):
            sheet.paste(draw_patrons_frame(side, f), (f * fw, row * fh))
        meta_sides[side] = {"row": row, "frames": frames, "fps": 4}

    sheet = sheet.resize(
        (fw * frames * scale, fh * len(sides) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "groups": meta_sides,
        }, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_guild_bg(os.path.join(ASSETS_DIR, "guild_bg.png"))
    generate_guild_mid(os.path.join(ASSETS_DIR, "guild_mid.png"))
    generate_torch_sheet(
        os.path.join(ASSETS_DIR, "guild_torch_sheet.png"),
        os.path.join(ASSETS_DIR, "guild_torch_sheet.json"),
    )
    generate_guild_fg(os.path.join(ASSETS_DIR, "guild_fg.png"))
    generate_patrons_sheet(
        os.path.join(ASSETS_DIR, "guild_patrons_sheet.png"),
        os.path.join(ASSETS_DIR, "guild_patrons_sheet.json"),
    )
    print("Generated 3D Fear & Hunger style guild assets with wall torches!")