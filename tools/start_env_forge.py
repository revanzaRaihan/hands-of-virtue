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

INK          = (8, 6, 9, 255)
VOID_PLUM    = (18, 11, 16, 255)
BARK_0       = (24, 17, 20, 255)
BARK_1       = (42, 30, 30, 255)
BARK_2       = (68, 52, 44, 255)
BARK_3       = (104, 84, 68, 255)
BARK_RIM     = (152, 134, 106, 255)

FOG_0        = (16, 15, 19, 255)
FOG_1        = (30, 30, 34, 255)
FOG_2        = (52, 52, 52, 255)
FOG_3        = (86, 82, 74, 255)
FOG_WARM     = (132, 114, 86, 255)

GRASS_RAMP = [
    (8, 7, 10, 255),
    (16, 16, 18, 255),
    (28, 30, 26, 255),
    (46, 48, 36, 255),
    (72, 70, 48, 255),
    (110, 98, 66, 255),
    (156, 138, 94, 255),
]

BARK_RAMP = [INK, VOID_PLUM, BARK_0, BARK_1, BARK_2, BARK_3, BARK_RIM]
FOG_RAMP  = [INK, FOG_0, FOG_1, FOG_2, FOG_3, FOG_WARM]

HAND_RAMP = [
    (10, 6, 8, 255),
    (32, 16, 20, 255),
    (68, 36, 34, 255),
    (114, 68, 54, 255),
    (162, 112, 86, 255),
    (204, 156, 120, 255),
    (238, 204, 168, 255),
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


def draw_gnarled_trunk(px, w, h, cx, width, depth, rng):
    """Painterly gnarled tree trunk with fBm bark, rim light, and ink hatching."""
    sway_phase = rng.uniform(0, math.tau)
    sway_amp = rng.uniform(3.0, 9.0) * (1.0 if depth > 0.5 else 0.5)
    half_w = width * 0.5

    for y in range(0, 305):
        ny = y / 305.0
        flare = 1.0 + (ny ** 3.2) * 0.45
        cur_cx = cx + math.sin(ny * 4.5 + sway_phase) * sway_amp
        cur_hw = half_w * flare + (value_noise(cx * 0.1, y * 0.06) - 0.5) * 3.5

        x0 = max(0, int(cur_cx - cur_hw - 1))
        x1 = min(w - 1, int(cur_cx + cur_hw + 1))

        for x in range(x0, x1 + 1):
            dx = (x - cur_cx) / max(1.0, cur_hw)
            if abs(dx) > 1.0:
                if abs(dx) <= 1.12 and depth > 0.6:
                    px[x, y] = INK
                continue

            # Cylindrical shading: light comes softly from center clearing
            nz = math.sqrt(max(0.0, 1.0 - dx * dx))
            light_dir = 1.0 if cur_cx < w * 0.5 else -1.0
            rim = max(0.0, dx * light_dir) ** 1.6 * (0.42 + 0.35 * (1.0 - depth))

            # Vertical gnarled bark grooves
            bark = (fbm(x * 0.18, y * 0.04) - 0.5) * 0.34
            groove = -0.14 if abs(math.sin(dx * 10.0 + bark * 5.0)) > 0.88 else 0.0

            # Fog/depth falloff: distant trunks blend into pale mist
            if depth < 0.45:
                lum = 0.22 + rim * 0.45 + bark * 0.4 + (1.0 - ny) * 0.08
                px[x, y] = pick_ramp(FOG_RAMP, lum, x, y, ink_hatch(x, y, lum) * 0.5)
            else:
                lum = 0.08 + nz * 0.18 + rim * 0.72 + bark + groove
                # Darken canopy top
                lum -= max(0.0, 0.24 - ny) * 0.9
                px[x, y] = pick_ramp(BARK_RAMP, lum, x, y, ink_hatch(x, y, lum))


def draw_gnarled_branch(px, w, h, x0, y0, x1, y1, r0, r1):
    dist = max(1, int(math.hypot(x1 - x0, y1 - y0)))
    for i in range(dist + 1):
        t = i / dist
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t + math.sin(t * math.pi) * 6.0
        r = r0 + (r1 - r0) * t
        ri = int(math.ceil(r + 1))
        for y in range(max(0, int(cy - ri)), min(h, int(cy + ri) + 1)):
            for x in range(max(0, int(cx - ri)), min(w, int(cx + ri) + 1)):
                d2 = ((x - cx) / max(0.8, r)) ** 2 + ((y - cy) / max(0.8, r)) ** 2
                if d2 <= 1.0:
                    lum = 0.06 + (1.0 - math.sqrt(d2)) * 0.20 + (fbm(x * 0.2, y * 0.2) - 0.5) * 0.18
                    px[x, y] = pick_ramp(BARK_RAMP, lum, x, y, ink_hatch(x, y, lum))


def generate_forest_bg(out_path, scale=2):
    w, h = 640, 360
    img = Image.new("RGBA", (w, h), INK)
    px = img.load()
    rng = random.Random(1666)

    # 1. Atmospheric misty forest depth (no sky — dim pale/warm center glow)
    for y in range(h):
        ny = y / float(h)
        for x in range(w):
            nx = (x - w * 0.5) / (w * 0.48)
            d = math.hypot(nx, (y - h * 0.44) / (h * 0.50))
            mist = fbm(x * 0.018, y * 0.022)
            # Subtle dim center illumination behind the Old God
            glow = max(0.0, 1.0 - d * 0.92) ** 1.4
            lum = 0.04 + glow * 0.58 + (mist - 0.5) * 0.26 - max(0.0, 0.20 - ny) * 0.8
            px[x, y] = pick_ramp(FOG_RAMP, lum, x, y, ink_hatch(x, y, lum) * 0.4)

    # 2. Distant ghostly tree trunks
    for tx in range(18, w - 10, 34):
        if 240 < tx < 400 and rng.random() < 0.45:
            continue
        draw_gnarled_trunk(px, w, h, tx + rng.randint(-8, 8), rng.randint(10, 18), depth=0.25, rng=rng)

    # 3. Mid-ground ancient trunks
    for tx in (36, 98, 162, 478, 542, 604):
        draw_gnarled_trunk(px, w, h, tx + rng.randint(-6, 6), rng.randint(20, 32), depth=0.68, rng=rng)

    # 4. Foreground framing colossal trunks + gnarled branches
    for tx, tw in ((12, 46), (628, 46)):
        draw_gnarled_trunk(px, w, h, tx, tw, depth=1.0, rng=rng)
        side = 1 if tx < w // 2 else -1
        for by in range(24, 210, 42):
            draw_gnarled_branch(px, w, h, tx + side * 14, by, tx + side * rng.randint(75, 130), by + rng.randint(10, 28), 6.0, 1.5)

    # 5. Dense hanging canopy blocking all sky at top
    for y in range(0, 68):
        ny = y / 68.0
        for x in range(w):
            n = fbm(x * 0.035, y * 0.045)
            if ny < 0.35 + n * 0.55:
                lum = 0.03 + (n - 0.4) * 0.14
                px[x, y] = pick_ramp(BARK_RAMP, lum, x, y)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def draw_fallen_silhouette(px, w, h, cx, cy, flip=1, is_lady=False):
    for y in range(cy - 6, cy + 14):
        for x in range(cx - 32, cx + 32):
            if 0 <= x < w and 0 <= y < h:
                d = math.hypot((x - cx) / 30.0, (y - (cy + 5)) / 7.5)
                if d < 1.0:
                    px[x, y] = INK

    for y in range(cy - 24, cy + 10):
        for x in range(cx - 28, cx + 28):
            if not (0 <= x < w and 0 <= y < h):
                continue
            dx = (x - cx) * flip
            dy = y - cy

            d_body = math.hypot((dx + 3) / (23.0 if is_lady else 19.0), (dy - 1) / (9.5 if is_lady else 7.2))
            d_head = math.hypot((dx - 16) / (6.8 if is_lady else 5.8), (dy + (8 if is_lady else 3)) / (6.8 if is_lady else 5.6))
            d_shld = math.hypot((dx - 9) / 9.5, (dy + (2 if is_lady else 0)) / 7.5)

            d = max(0.0, min(d_body, d_head, d_shld) + (fbm(x * 0.14, y * 0.14) - 0.5) * 0.14)
            if d > 1.0:
                continue

            if d > 0.90:
                px[x, y] = INK
            else:
                rim = max(0.0, -dy / 14.0) * (d ** 1.6)
                lum = 0.06 + rim * (0.68 if is_lady else 0.44) + (fbm(x * 0.2, y * 0.2) - 0.5) * 0.14
                ramp = HAND_RAMP[:5] if is_lady else BARK_RAMP[:6]
                px[x, y] = pick_ramp(ramp, lum, x, y, ink_hatch(x, y, lum))


def generate_start_ground(out_path, scale=2):
    w, h = 640, 360
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(777)

    # 1. Painterly aftermath grassland
    for x in range(w):
        horizon = int(268 + math.sin(x * 0.015) * 6 + math.cos(x * 0.04) * 3 + (value_noise(x * 0.03, 1.0) - 0.5) * 6)
        for y in range(horizon, h):
            t = (y - horizon) / max(1.0, h - horizon)
            # Center clearing glow on the ground
            center_glow = max(0.0, 1.0 - abs(x - w * 0.5) / (w * 0.42)) * (1.0 - t * 0.65)
            n = fbm(x * 0.03, y * 0.05)
            fine = fbm(x * 0.14, y * 0.18)
            lum = 0.06 + center_glow * 0.48 + (n - 0.5) * 0.28 + (fine - 0.5) * 0.16 - t * 0.22
            px[x, y] = pick_ramp(GRASS_RAMP, lum, x, y, ink_hatch(x, y, lum))

    # 2. Lady & fallen townsfolk silhouettes on the ground
    draw_fallen_silhouette(px, w, h, 174, 294, flip=1, is_lady=True)
    draw_fallen_silhouette(px, w, h, 82, 286, flip=1, is_lady=False)
    draw_fallen_silhouette(px, w, h, 456, 290, flip=-1, is_lady=False)
    draw_fallen_silhouette(px, w, h, 552, 298, flip=-1, is_lady=False)

    # 3. Wind-swept painterly foreground grass tufts
    for gx in range(4, w - 4, 5):
        base_y = rng.randint(280, h - 1)
        if 220 < gx < 420 and base_y > 304:
            continue
        gh = rng.randint(9, 22)
        lean = rng.uniform(-5.0, 5.0)
        for dy in range(gh):
            t = dy / max(1, gh - 1)
            bx = int(gx + lean * (t ** 1.4))
            by = base_y - dy
            if 0 <= bx < w and 0 <= by < h:
                lum = 0.10 + t * 0.42 * (1.0 - abs(gx - w * 0.5) / (w * 0.55))
                px[bx, by] = pick_ramp(GRASS_RAMP, lum, bx, by)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_floating_hands(out_left, out_right, scale=2):
    """High-detail painterly floating fists matching the boss head shading."""
    w, h = 84, 84
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 42, 40

    # Precompute 3D fist heightfield
    hmap = {}
    for y in range(8, 76):
        for x in range(8, 76):
            # Main clenched palm
            d_palm = math.hypot((x - cx) / 24.0, (y - (cy + 2)) / 21.0)
            # Four knuckles along top ridge
            knuckles = [
                math.hypot((x - (cx - 14 + i * 9.3)) / 6.5, (y - (cy - 15 + (2 if i in (0, 3) else 0))) / 6.0)
                for i in range(4)
            ]
            # Braced thumb on inner right side
            d_thumb = math.hypot((x - (cx + 18)) / 9.0, (y - (cy + 4)) / 10.5)
            # Floating leather wrist band at base
            d_cuff = math.hypot((x - cx) / 15.0, (y - (cy + 24)) / 6.5)

            d = min(d_palm, d_thumb, d_cuff, *knuckles) + (fbm(x * 0.14, y * 0.14) - 0.5) * 0.08
            if d > 1.0:
                continue

            hv = math.sqrt(max(0.0, 1.0 - d * d))
            # Boost knuckle & thumb height
            for kd in knuckles:
                if kd < 1.0:
                    hv = max(hv, math.sqrt(1.0 - kd * kd) * 1.12)
            if d_thumb < 1.0:
                hv = max(hv, math.sqrt(1.0 - d_thumb * d_thumb) * 1.05)

            is_cuff = (d_cuff < 0.95 and d_palm > 0.88)
            hmap[(x, y)] = (hv, d, is_cuff)

    lx, ly, lz = -0.35, -0.62, 0.70
    for (x, y), (hv, dv, is_cuff) in hmap.items():
        if dv > 0.92:
            px[x, y] = INK
            continue

        hl = hmap.get((x - 1, y), (hv * 0.5, 1.0, False))[0]
        hr = hmap.get((x + 1, y), (hv * 0.5, 1.0, False))[0]
        hu = hmap.get((x, y - 1), (hv * 0.5, 1.0, False))[0]
        hd = hmap.get((x, y + 1), (hv * 0.5, 1.0, False))[0]

        nx, ny, nz = (hl - hr) * 2.5, (hu - hd) * 2.5, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        ndotl = max(0.0, (nx * lx + ny * ly + nz * lz) * inv)
        grain = (fbm(x * 0.22, y * 0.22) - 0.5) * 0.18
        lum = 0.12 + ndotl * 0.74 + grain

        ramp = BARK_RAMP if is_cuff else HAND_RAMP
        if (abs(hl - hr) + abs(hu - hd)) > 0.26 and lum < 0.5:
            px[x, y] = INK
        else:
            px[x, y] = pick_ramp(ramp, lum, x, y, ink_hatch(x, y, lum))

    left_scaled = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    left_scaled.save(out_left)
    left_scaled.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(out_right)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_forest_bg(os.path.join(ASSETS_DIR, "start_forest_bg.png"))
    generate_start_ground(os.path.join(ASSETS_DIR, "start_ground.png"))
    generate_floating_hands(
        os.path.join(ASSETS_DIR, "start_hand_l.png"),
        os.path.join(ASSETS_DIR, "start_hand_r.png"),
    )
    print("Generated Fear & Hunger style forest, ground, and floating hands!")