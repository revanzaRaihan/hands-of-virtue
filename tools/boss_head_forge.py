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

# Fear & Hunger inspired painterly palette:
# Pitch ink -> dried-blood burgundy/plum shadows -> stained ochre -> pale bone ivory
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


def draw_twisted_horn(px, w, h, cx, base_y, side, seed_off=0.0):
    """Sculpted, cracked, twisted bone horn with heavy ink ridges & stained crevices."""
    steps = 120
    segments = []
    for i in range(steps):
        t = i / (steps - 1)
        twist = math.sin(t * math.pi * 2.3 + seed_off) * 7.0 * t
        hx = cx + side * (24 + math.sin(t * math.pi * 0.76) * 70 - (t ** 2.15) * 24 + twist)
        hy = base_y - (t ** 1.06) * 74 - math.sin(t * math.pi * 1.1) * 12 + math.cos(t * math.pi * 2.5 + seed_off) * 3.5
        r = max(1.6, 13.5 * ((1.0 - t) ** 0.74) + math.sin(t * 32.0) * 0.75)
        segments.append((t, hx, hy, r))

    for t, hx, hy, r in segments:
        ri = int(math.ceil(r + 2))
        y0, y1 = max(0, int(hy - ri)), min(h - 1, int(hy + ri))
        x0, x1 = max(0, int(hx - ri)), min(w - 1, int(hx + ri))
        ring_wave = math.sin(t * 48.0 + seed_off)

        for y in range(y0, y1 + 1):
            dy = (y - hy) / r
            dy2 = dy * dy
            if dy2 > 1.35:
                continue
            for x in range(x0, x1 + 1):
                dx = (x - hx) / r
                d2 = dx * dx + dy2
                if d2 > 1.0:
                    if d2 <= 1.30 and px[x, y][3] == 0:
                        px[x, y] = INK
                    continue

                nz = math.sqrt(max(0.0, 1.0 - d2))
                ang = math.atan2(dy, dx)
                flute = math.sin(ang * 3.0 + t * 22.0 * side) * 0.14
                # Top-left directional key light + eerie rim
                ndotl = max(0.0, -dx * 0.35 - dy * 0.75 + nz * 0.55)
                rim = ((1.0 - nz) ** 2.0) * max(0.0, -dy * 0.6 + dx * side * 0.4)
                grain = (fbm(x * 0.18, y * 0.18) - 0.5) * 0.24
                crack = -0.25 if abs(value_noise(x * 0.22 + t * 4.0, y * 0.22) - 0.5) < 0.025 else 0.0

                lum = 0.18 + ndotl * 0.62 + rim * 0.35 + ring_wave * 0.12 + flute + grain + crack
                # Darken horn base where it erupts from the skull
                lum -= max(0.0, 0.22 - t) * 1.1
                px[x, y] = pick_ramp(HORN_RAMP, lum, x, y, ink_hatch(x, y, lum))


def draw_withered_tendril(px, w, h, x0, y0, length, base_w, curl_dir, rng, front=False):
    """Mummified, sinewy strips of withered skin hanging from the jaw."""
    steps = int(length * 1.5)
    freq = rng.uniform(0.045, 0.095)
    phase = rng.uniform(0, math.tau)
    drift = rng.uniform(-0.14, 0.14) + curl_dir * 0.26

    cur_x = float(x0)
    for i in range(steps):
        t = i / max(1, steps - 1)
        cur_y = y0 + t * length
        cur_x += math.sin(t * length * freq + phase) * 0.42 + drift * (0.35 + t * 1.35)

        knot = math.sin(t * 14.0 + phase) * 0.20
        rad = max(1.0, base_w * ((1.0 - t) ** 0.68) * (1.0 + knot))
        ri = int(math.ceil(rad + 1.5))

        for y in range(max(0, int(cur_y - ri)), min(h, int(cur_y + ri) + 1)):
            for x in range(max(0, int(cur_x - ri)), min(w, int(cur_x + ri) + 1)):
                dx = (x - cur_x) / rad
                dy = (y - cur_y) / rad
                d2 = dx * dx + dy * dy
                if d2 > 1.0:
                    if d2 <= 1.38 and px[x, y][3] == 0:
                        px[x, y] = INK
                    continue

                nz = math.sqrt(max(0.0, 1.0 - d2))
                # Vertical sinew striations + oil-stained crevices
                sinew = math.sin(dx * 5.0 + fbm(x * 0.15, y * 0.08) * 3.0) * 0.12
                ndotl = max(0.0, -dx * 0.45 - dy * 0.25 + nz * 0.68)
                grain = (fbm(x * 0.20, y * 0.12) - 0.5) * 0.24
                depth_fade = 0.0 if front else -0.14
                # Bruised tips
                tip_bruise = -0.18 * (t ** 1.8)

                lum = 0.12 + ndotl * 0.64 + sinew + grain + depth_fade + tip_bruise
                px[x, y] = pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum))


def _head_height(x, y, cx, cy):
    """3D anatomical heightfield for a gaunt, withered Old God face."""
    nx = (x - cx) / 42.0
    ny = (y - cy) / 52.0

    # Skull silhouette: broad cranium, hollow sunken cheeks, narrow withered jaw
    cheek_pinch = 1.0 - 0.22 * math.exp(-((ny - 0.34) ** 2) / 0.12)
    jaw_taper = 1.0 - max(0.0, ny - 0.22) * 0.40
    brow_flare = 1.0 + 0.10 * math.exp(-((ny + 0.24) ** 2) / 0.08)
    w_mod = max(0.25, cheek_pinch * jaw_taper * brow_flare)

    n_edge = (fbm(x * 0.08, y * 0.08) - 0.5) * 0.14
    dist = math.hypot(nx / w_mod, ny) + n_edge

    # Torn hollow arch at bottom of jaw
    if ny > 0.54:
        dist += math.exp(-((nx * 2.1) ** 2)) * 0.30

    if dist > 1.0:
        return -1.0, dist

    # Base dome height
    h = math.sqrt(max(0.0, 1.0 - dist * dist))

    # Heavy protruding brow ridge
    brow = 0.24 * math.exp(-(((x - cx) / 28.0) ** 2 + ((y - (cy - 12)) / 6.5) ** 2))
    # Deeply hollowed orbital eye sockets
    sock_l = 0.42 * math.exp(-(((x - (cx - 14)) / 9.5) ** 2 + ((y - (cy + 1)) / 7.2) ** 2))
    sock_r = 0.42 * math.exp(-(((x - (cx + 14)) / 9.5) ** 2 + ((y - (cy + 1)) / 7.2) ** 2))
    # Sharp gaunt cheekbones
    cheek_l = 0.22 * math.exp(-(((x - (cx - 21)) / 9.0) ** 2 + ((y - (cy + 11)) / 7.5) ** 2))
    cheek_r = 0.22 * math.exp(-(((x - (cx + 21)) / 9.0) ** 2 + ((y - (cy + 11)) / 7.5) ** 2))
    # Sunken hollow under cheekbones
    hollow_l = 0.20 * math.exp(-(((x - (cx - 17)) / 7.5) ** 2 + ((y - (cy + 24)) / 9.0) ** 2))
    hollow_r = 0.20 * math.exp(-(((x - (cx + 17)) / 7.5) ** 2 + ((y - (cy + 24)) / 9.0) ** 2))
    # Sharp nasal bridge & sunken nasal cavity
    nose = 0.26 * math.exp(-(((x - cx) / 4.2) ** 2 + ((y - (cy + 4)) / 12.0) ** 2))
    nostril = 0.24 * math.exp(-(((x - cx) / 5.5) ** 2 + ((y - (cy + 15)) / 4.2) ** 2))
    # Withered vertical skin wrinkles & forehead furrows
    wrinkles = math.sin(nx * 18.0 + fbm(x * 0.14, y * 0.14) * 3.5) * 0.04
    furrows = math.sin((y - cy) * 0.55) * 0.05 * math.exp(-(((y - (cy - 22)) / 10.0) ** 2))

    # Gnarled mouth chasm
    mouth = 0.36 * math.exp(-(((x - cx) / 14.0) ** 2 + ((y - (cy + 28)) / 5.5) ** 2))

    total_h = h + brow + cheek_l + cheek_r + nose + wrinkles + furrows - sock_l - sock_r - hollow_l - hollow_r - nostril - mouth
    return max(0.0, total_h), dist


def generate_boss_head(out_path, scale=2):
    """High-detail Fear & Hunger style painterly pixel-art floating Old God head."""
    w, h = 220, 240
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(6661)

    cx, cy = 110, 96

    # 1. Twisted bone horns
    draw_twisted_horn(px, w, h, cx, cy - 16, side=-1, seed_off=0.25)
    draw_twisted_horn(px, w, h, cx, cy - 16, side=1, seed_off=1.85)

    # 2. Back layer of withered skin tendrils
    back_tendrils = [
        (cx - 32, cy + 18, 92, 6.2, -0.52),
        (cx - 21, cy + 26, 106, 7.0, -0.22),
        (cx - 9,  cy + 30, 88, 5.8, -0.08),
        (cx + 9,  cy + 30, 92, 6.0,  0.10),
        (cx + 21, cy + 25, 108, 7.2,  0.26),
        (cx + 32, cy + 16, 90, 6.0,  0.52),
    ]
    for tx, ty, tlen, tw, curl in back_tendrils:
        draw_withered_tendril(px, w, h, tx, ty, tlen, tw, curl, rng, front=False)

    # 3. Sculpted 3D-normal-shaded head with painterly ink hatching & bruised stains
    # Precompute heightfield for crisp normal calculation
    hmap = {}
    dmap = {}
    for y in range(28, 168):
        for x in range(52, 168):
            hv, dv = _head_height(x, y, cx, cy)
            if hv >= 0.0:
                hmap[(x, y)] = hv
                dmap[(x, y)] = dv

    # Key light from upper-left + dim pale fill from right
    lx, ly, lz = -0.36, -0.58, 0.73

    for (x, y), hv in hmap.items():
        dv = dmap[(x, y)]
        # Heavy dark ink contour along outer edge
        if dv > 0.94:
            px[x, y] = INK
            continue

        # Finite-difference surface normal from heightfield
        hl = hmap.get((x - 1, y), hv * 0.6)
        hr = hmap.get((x + 1, y), hv * 0.6)
        hu = hmap.get((x, y - 1), hv * 0.6)
        hd = hmap.get((x, y + 1), hv * 0.6)

        nx = (hl - hr) * 2.8
        ny = (hu - hd) * 2.8
        nz = 1.0
        inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        nx, ny, nz = nx * inv_len, ny * inv_len, nz * inv_len

        ndotl = max(0.0, nx * lx + ny * ly + nz * lz)
        # Rim light catching gaunt outer silhouette
        rim = max(0.0, (dv - 0.68) / 0.32) ** 1.8 * 0.38

        # Painterly oil-stain blotches (bruised skin & aged bone)
        stain = (fbm(x * 0.11, y * 0.11) - 0.5) * 0.28
        fine = (fbm(x * 0.30, y * 0.30) - 0.5) * 0.14

        # Ambient occlusion in deep sockets & mouth
        ao = min(1.0, hv * 1.15)
        lum = (0.08 + ndotl * 0.76 + rim) * ao + stain + fine

        # Harsh ink crease lines where slope is very steep
        if (abs(hl - hr) + abs(hu - hd)) > 0.26 and lum < 0.45:
            px[x, y] = INK
        else:
            px[x, y] = pick_ramp(FLESH_RAMP, lum, x, y, ink_hatch(x, y, lum))

    # 4. Exposed crooked teeth / grimace inside the mouth chasm
    for tx in range(cx - 10, cx + 11, 3):
        ty = cy + 27 + (1 if abs(tx - cx) > 6 else 0)
        if (tx, ty) in hmap:
            px[tx, ty] = BONE_LIGHT
            px[tx, ty + 1] = BONE_MID
            px[tx + 1, ty] = INK
            px[tx, ty - 1] = INK

    # 5. Front withered skin tendrils framing the jaw
    front_tendrils = [
        (cx - 25, cy + 24, 62, 5.0,  0.34),
        (cx - 14, cy + 32, 74, 4.3, -0.14),
        (cx + 14, cy + 32, 76, 4.5,  0.16),
        (cx + 25, cy + 22, 64, 5.2, -0.32),
        (cx - 34, cy + 12, 80, 4.0, -0.40),
        (cx + 34, cy + 12, 84, 4.2,  0.44),
    ]
    for tx, ty, tlen, tw, curl in front_tendrils:
        draw_withered_tendril(px, w, h, tx, ty, tlen, tw, curl, rng, front=True)

    # 6. Eerie pinprick glowing eyes deep inside the blackened sockets
    for ex, ey in ((cx - 14, cy + 1), (cx + 14, cy + 2)):
        for y in range(ey - 10, ey + 11):
            for x in range(ex - 10, ex + 11):
                d = math.hypot((x - ex) * 0.95, (y - ey) * 1.1)
                if d < 9.0 and 0 <= x < w and 0 <= y < h:
                    if d <= 1.8:
                        px[x, y] = EYE_CORE
                    elif d <= 3.0:
                        px[x, y] = EYE_MID
                    else:
                        t = 1.0 - (d - 3.0) / 6.0
                        bayer = BAYER_4X4[y & 3][x & 3] / 16.0
                        if t * t > bayer * 0.72:
                            br, bg, bb, ba = px[x, y]
                            a = t * 0.60
                            px[x, y] = (
                                min(255, int(br + EYE_HALO[0] * a)),
                                min(255, int(bg + EYE_HALO[1] * a)),
                                min(255, int(bb + EYE_HALO[2] * a)),
                                255,
                            )

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def preview_head():
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((720, 720))
    pygame.display.set_caption("Joulupukki Head Preview")
    clock = pygame.time.Clock()

    head = pygame.image.load(os.path.join(ASSETS_DIR, "boss_joulupukki_head.png")).convert_alpha()
    t = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        t += dt
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return

        screen.fill((10, 8, 10))
        tilt = -9.0 + math.sin(t * 0.9) * 2.5
        rot = pygame.transform.rotate(head, tilt)
        rect = rot.get_rect(center=(360, int(360 + math.sin(t * 1.3) * 8)))
        screen.blit(rot, rect)
        pygame.display.flip()


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_boss_head(os.path.join(ASSETS_DIR, "boss_joulupukki_head.png"))
    print("Generated: assets/boss_joulupukki_head.png")
    if "--preview" in sys.argv:
        preview_head()