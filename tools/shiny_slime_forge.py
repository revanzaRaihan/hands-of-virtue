"""Pure-Python pixel-art sprite sheet forge for the Shiny (coin-bulging) Green Slime.

Generates assets/slime_shiny_sheet.png and assets/slime_shiny_sheet.json matching
the exact 32x32 (scaled 3x -> 96x96) 8x5 layout, Bayer dithering, and green palette
of slime_sheet.png, while visibly bulging with gleaming gold coins digesting inside.
"""

import json
import math
import os
import struct
import zlib

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

BAYER_4X4 = [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5],
]

# Same green slime palette as sprite_forge.py (still unmistakably a green slime)
SLIME_PALETTE = [
    (22, 72, 48),    # Deep shadow
    (40, 120, 62),   # Shadow
    (68, 174, 78),   # Base green
    (118, 218, 96),  # Lit green
    (186, 248, 152), # Specular highlight
]

# Stretched translucent green-gold membrane directly over bulging internal coins
STRETCHED_PALETTE = [
    (52, 126, 56),
    (96, 178, 66),
    (148, 214, 82),
    (204, 236, 108),
    (242, 250, 168),
]

# Gold coin colors viewed through translucent green jelly (rich gold with warm-green rim)
COIN_RIM_COL = (128, 112, 30)
COIN_SHADOW_COL = (196, 142, 34)
COIN_MID_COL = (244, 198, 56)
COIN_LIT_COL = (255, 236, 118)
COIN_GLINT_COL = (255, 254, 212)

# Unfiltered gold colors for coins spilling out on death
SPILL_RIM_COL = (146, 92, 20)
SPILL_MID_COL = (248, 196, 52)
SPILL_LIT_COL = (255, 242, 148)

HIT_PALETTE = [
    (190, 205, 148),
    (226, 236, 184),
    (248, 248, 214),
    (255, 255, 245),
]

LIGHT_DIR = (-0.55, -0.65, 0.52)


def write_png_rgba(path, width, height, pixels):
    """Write an RGBA pixel buffer (list of (r,g,b,a) tuples, row-major) to PNG."""
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # Filter type 0 (None)
        row_start = y * width
        for x in range(width):
            r, g, b, a = pixels[row_start + x]
            raw.append(r)
            raw.append(g)
            raw.append(b)
            raw.append(a)

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    with open(path, "wb") as fp:
        fp.write(b"\x89PNG\r\n\x1a\n")
        fp.write(chunk(b"IHDR", ihdr))
        fp.write(chunk(b"IDAT", idat))
        fp.write(chunk(b"IEND", b""))


def dither_pick(val, palette, x, y, strength=0.14):
    val = max(0.0, min(0.999, val))
    threshold = (BAYER_4X4[y % 4][x % 4] / 16.0 - 0.5) * strength
    idx = int(max(0.0, min(0.999, val + threshold)) * len(palette))
    return palette[idx]


def blend_rgb(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def apply_outline(buf, w, h, dark_col=(14, 42, 30), lit_col=(62, 128, 66)):
    out = list(buf)
    for y in range(h):
        for x in range(w):
            if buf[y * w + x][3] == 0:
                neighbors = []
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and buf[ny * w + nx][3] > 0:
                        neighbors.append((dx, dy))
                if neighbors:
                    is_lit = any(dx > 0 or dy > 0 for dx, dy in neighbors)
                    col = lit_col if is_lit else dark_col
                    out[y * w + x] = (*col, 255)
    return out


def draw_shiny_slime_frame(state, f, total_frames=8):
    w, h = 32, 32
    buf = [(0, 0, 0, 0)] * (w * h)
    t = f / total_frames
    phase = t * math.tau

    # Keep base core near normal slime size so internal coins visibly BULGE outward!
    cx, cy = 16.0, 22.0
    rx, ry = 8.5, 6.4
    jump_y = 0.0
    tilt = 0.0
    eye_style = "normal"
    palette = SLIME_PALETTE
    stretched_pal = STRETCHED_PALETTE
    alpha = 255
    rattle_x = 0.0
    rattle_y = 0.0

    if state == "idle":
        squash = math.sin(phase) * 0.11
        rx *= 1.0 + squash
        ry *= 1.0 - squash
        cy += squash * 1.8
        rattle_y = math.sin(phase + 0.6) * 0.40

    elif state == "walk":
        hop = max(0.0, math.sin(phase))
        jump_y = -hop * 4.6
        stretch = math.sin(phase) * 0.20
        rx *= 1.0 - stretch * 0.65
        ry *= 1.0 + stretch
        tilt = 0.11
        rattle_y = math.sin(phase - 0.8) * 0.70

    elif state == "sprint":
        hop = abs(math.sin(phase * 2.0))
        jump_y = -hop * 6.0
        stretch = (hop - 0.5) * 0.40
        rx *= 1.0 - stretch * 0.55
        ry *= 1.0 + stretch
        tilt = 0.25
        eye_style = "panic"
        rattle_x = math.sin(phase * 2.0) * 0.55
        rattle_y = math.cos(phase * 2.0) * 0.75

    elif state == "hit":
        impact = math.sin(t * math.pi)
        rx *= 1.0 + impact * 0.36
        ry *= 1.0 - impact * 0.34
        cy += impact * 2.4
        cx -= impact * 1.8
        eye_style = "hurt"
        rattle_x = math.sin(f * 2.2) * 1.0
        rattle_y = -impact * 0.7
        if f in (0, 1, 2):
            palette = HIT_PALETTE
            stretched_pal = HIT_PALETTE

    elif state == "death":
        rx = min(11.4, rx * (1.0 + t * 0.42))
        ry *= max(0.20, 1.0 - t * 0.82)
        cy += t * 4.4
        eye_style = "dead"
        alpha = int(255 * max(0.0, 1.0 - max(0.0, (t - 0.45) / 0.55)))

    cy += jump_y

    # Internal digesting coins: (rel_x, rel_y, coin_rx, coin_ry, outer_lump_pad, tilt_rad)
    # The outer coins sit RIGHT against the jelly wall, pushing distinct lumpy coin-shaped
    # bulges outward in the green silhouette while keeping the right face & eyes crisp!
    coin_specs = [
        # Big coin bulging out the LEFT flank!
        (-0.96, -0.02, 2.50, 2.75, 1.25, -0.25),
        # Big coin bulging out the TOP-LEFT crown!
        (-0.46, -0.96, 2.60, 2.35, 1.25, 0.28),
        # Coin bulging out the TOP-CENTER crown!
        (0.22, -0.88, 2.20, 2.10, 1.15, -0.22),
        # Heavy center-belly coin glowing deep inside
        (-0.22, 0.14, 2.55, 2.20, 0.90, -0.08),
        # Lower-front coin bulging subtly under the chin/cheek (below eyes)
        (0.50, 0.26, 2.15, 1.95, 1.10, 0.20),
    ]

    coins_world = []
    for idx, (ox, oy, crx, cry, lpad, ang) in enumerate(coin_specs):
        jostle = math.sin(phase + idx * 1.45) * 0.28
        wx = cx + ox * rx + rattle_x + jostle * 0.40
        wy = cy + oy * ry + rattle_y + jostle * 0.30
        if state == "death":
            wx = cx + ox * rx * (1.0 + t * 0.10)
            wy = cy + oy * ry * max(0.25, 1.0 - t * 0.48)
            lpad *= max(0.45, 1.0 - t * 0.55)
        coins_world.append((wx, wy, crx, cry, lpad, ang, idx))

    # 1. Ground shadow (clamped cleanly inside frame)
    if alpha > 40:
        sh_rx = min(11.8, rx * (1.10 - abs(jump_y) * 0.04))
        sh_ry = 2.5
        sh_y = 26.8
        for y in range(23, 30):
            for x in range(3, 29):
                if ((x - cx) / max(1.0, sh_rx)) ** 2 + ((y - sh_y) / sh_ry) ** 2 <= 1.0:
                    buf[y * w + x] = (18, 42, 30, int(92 * (alpha / 255.0)))

    # 2. Shaded lumpy green slime body (smooth-union of slime dome + outward coin bulges!)
    body_mask = [False] * (w * h)
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            dx = (x - cx - (cy - y) * tilt) / max(0.5, rx)
            dy = (y - cy) / max(0.5, ry)
            if dy > 0:
                dy *= 1.42
            base_d2 = dx * dx + dy * dy

            # Smooth metaball-style union with each coin's stretched green jelly lump!
            # Produces unmistakable round coin bumps pushing outward from inside the slime!
            best_lump_d2 = 9.0
            stretch_amt = 0.0
            for wx, wy, crx, cry, lpad, ang, _ in coins_world:
                ca, sa = math.cos(ang), math.sin(ang)
                rx_l = (x - wx) * ca + (y - wy) * sa
                ry_l = -(x - wx) * sa + (y - wy) * ca
                lrx = crx + lpad
                lry = cry + lpad
                ld2 = (rx_l / lrx) ** 2 + (ry_l / lry) ** 2
                if ld2 < best_lump_d2:
                    best_lump_d2 = ld2
                if ld2 < 1.35:
                    stretch_amt = max(stretch_amt, 1.0 - ld2 / 1.35)

            # Smooth-min between base dome and nearest coin bulge so the jelly stretches smoothly around coins
            eff_d2 = min(base_d2, best_lump_d2)
            if base_d2 < 1.35 and best_lump_d2 < 1.35:
                # Subtle fillet where coin lump joins main dome
                eff_d2 -= 0.14 * max(0.0, 1.0 - abs(base_d2 - best_lump_d2))

            if eff_d2 <= 1.0:
                body_mask[y * w + x] = True
                nz = math.sqrt(max(0.0, 1.0 - max(0.0, eff_d2)))
                diff = max(0.0, dx * LIGHT_DIR[0] + dy * LIGHT_DIR[1] + nz * LIGHT_DIR[2])
                rim = (1.0 - nz) ** 2.4 * 0.30
                val = 0.14 + diff * 0.76 + rim + stretch_amt * 0.16
                if math.hypot(dx + 0.24, dy + 0.42) < 0.20:
                    val = 0.98

                # Over tightly stretched bulging membrane, tint subtly warmer lime-green
                use_pal = stretched_pal if (best_lump_d2 < 0.92 and base_d2 > 0.72 and state != "death") else palette
                col = dither_pick(val, use_pal, x, y, strength=0.14)
                buf[y * w + x] = (*col, alpha)

    # 3. Render digesting gold coins visible INSIDE the translucent green belly!
    if alpha > 25 and not (state == "hit" and f in (0, 1)):
        for wx, wy, crx, cry, _, ang, idx in coins_world:
            ca, sa = math.cos(ang), math.sin(ang)
            shimmer = (math.sin(phase * 2.0 + idx * 1.7) + 1.0) * 0.5
            x0 = max(2, int(wx - crx - 2))
            x1 = min(w - 3, int(wx + crx + 2))
            y0 = max(2, int(wy - cry - 2))
            y1 = min(h - 3, int(wy + cry + 2))
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    if not body_mask[y * w + x]:
                        continue
                    # Always preserve at least a 1px translucent green jelly membrane over outer edge
                    if (
                        not body_mask[y * w + (x - 1)]
                        or not body_mask[y * w + (x + 1)]
                        or not body_mask[(y - 1) * w + x]
                        or not body_mask[(y + 1) * w + x]
                    ):
                        rx_l = (x - wx) * ca + (y - wy) * sa
                        ry_l = -(x - wx) * sa + (y - wy) * ca
                        cd = (rx_l / crx) ** 2 + (ry_l / cry) ** 2
                        if cd <= 1.05:
                            cur = buf[y * w + x]
                            tinted = blend_rgb(cur[:3], COIN_LIT_COL, 0.30)
                            buf[y * w + x] = (*tinted, alpha)
                        continue

                    rx_l = (x - wx) * ca + (y - wy) * sa
                    ry_l = -(x - wx) * sa + (y - wy) * ca
                    cd = (rx_l / crx) ** 2 + (ry_l / cry) ** 2
                    if cd <= 0.90:
                        if cd >= 0.52:
                            coin_col = COIN_RIM_COL
                        else:
                            shade = (rx_l / crx) * -0.5 + (ry_l / cry) * -0.5
                            if shade > 0.22 or (shimmer > 0.78 and shade > -0.05):
                                coin_col = COIN_GLINT_COL if shimmer > 0.72 else COIN_LIT_COL
                            elif shade > -0.18:
                                coin_col = COIN_MID_COL
                            else:
                                coin_col = COIN_SHADOW_COL

                        # 22% green jelly veil so coins clearly sit INSIDE the green slime
                        cur = buf[y * w + x]
                        merged = blend_rgb(coin_col, cur[:3], 0.22)
                        buf[y * w + x] = (*merged, alpha)

    # 4. Death droplets + bursting gold coins spilling out of the defeated slime!
    if state == "death" and f >= 1:
        for i in range(6):
            ang = (i / 6.0) * math.tau + 0.3
            dist = min(10.5, rx * (0.50 + t * 0.55))
            dx = int(cx + math.cos(ang) * dist)
            dy = int(cy - 2 + math.sin(ang) * (dist * 0.30) - (1.0 - t) * 4.8)
            if 3 <= dx < w - 3 and 3 <= dy < h - 3 and alpha > 20:
                if i % 2 == 0:
                    buf[dy * w + dx] = (*SPILL_LIT_COL, alpha)
                    buf[dy * w + (dx + 1)] = (*SPILL_MID_COL, alpha)
                    buf[(dy + 1) * w + dx] = (*SPILL_RIM_COL, alpha)
                else:
                    buf[dy * w + dx] = (*SLIME_PALETTE[3], alpha)

    # 5. Crisp pixel outline (matching regular slime's dark-green outline)
    if alpha > 30:
        buf = apply_outline(buf, w, h)

    # 6. Eyes (facing right by default — crisp on clean green jelly)
    if state != "death" or f < 3:
        ex1, ex2 = int(cx + 2), int(cx + 6)
        ey = int(cy - ry * 0.24)
        eye_col = (16, 24, 22, alpha)
        shine = (255, 255, 255, alpha)
        gold_glint = (255, 238, 124, alpha)

        for ex in (ex1, ex2):
            if 1 <= ex < w - 1 and 1 <= ey < h - 1:
                if eye_style == "normal":
                    buf[ey * w + ex] = eye_col
                    buf[(ey + 1) * w + ex] = eye_col
                    buf[(ey - 1) * w + ex] = gold_glint if ex == ex1 else eye_col
                elif eye_style == "panic":
                    for ox in (-1, 0):
                        for oy in (-1, 0, 1):
                            if 0 <= ex + ox < w and 0 <= ey + oy < h:
                                buf[(ey + oy) * w + (ex + ox)] = shine
                    buf[ey * w + ex] = eye_col
                elif eye_style == "hurt":
                    buf[ey * w + ex] = eye_col
                    buf[(ey - 1) * w + (ex - 1)] = eye_col
                    buf[(ey + 1) * w + (ex - 1)] = eye_col
                elif eye_style == "dead":
                    buf[ey * w + ex] = eye_col
                    buf[ey * w + (ex - 1)] = eye_col

    # 7. Twinkling golden "shiny" pixel sparkles orbiting & gleaming across frames 0..7
    if state != "death" and alpha > 80:
        sparkle_sites = [
            (int(cx - rx - 3), int(cy - ry + 1), 0),
            (int(cx + rx + 2), int(cy - ry + 2), 2),
            (int(cx - 2), int(cy - ry - 4), 4),
            (int(cx - rx - 2), int(cy + 2), 6),
        ]
        for sx, sy, start_f in sparkle_sites:
            age = (f - start_f) % total_frames
            if age in (0, 1, 2):
                if 2 <= sx < w - 2 and 2 <= sy < h - 2:
                    if age == 1:
                        buf[sy * w + sx] = (255, 254, 224, 255)
                        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            buf[(sy + oy) * w + (sx + ox)] = (255, 218, 86, 235)
                    else:
                        buf[sy * w + sx] = (255, 236, 130, 220)

    return buf


def scale_nearest(buf, w, h, scale):
    sw, sh = w * scale, h * scale
    out = [(0, 0, 0, 0)] * (sw * sh)
    for y in range(h):
        for x in range(w):
            px = buf[y * w + x]
            if px[3] == 0:
                continue
            for dy in range(scale):
                row_off = (y * scale + dy) * sw + x * scale
                for dx in range(scale):
                    out[row_off + dx] = px
    return out, sw, sh


def generate_shiny_slime_sheet(out_sheet, out_meta, scale=3):
    states = ["idle", "walk", "sprint", "hit", "death"]
    frames_per_state = 8
    fw, fh = 32, 32
    sheet_w = fw * frames_per_state
    sheet_h = fh * len(states)
    sheet_buf = [(0, 0, 0, 0)] * (sheet_w * sheet_h)

    for row, state in enumerate(states):
        for f in range(frames_per_state):
            frame = draw_shiny_slime_frame(state, f, frames_per_state)
            ox = f * fw
            oy = row * fh
            for y in range(fh):
                src_off = y * fw
                dst_off = (oy + y) * sheet_w + ox
                sheet_buf[dst_off : dst_off + fw] = frame[src_off : src_off + fw]

    scaled_buf, sw, sh = scale_nearest(sheet_buf, sheet_w, sheet_h, scale)
    write_png_rgba(out_sheet, sw, sh, scaled_buf)

    meta = {
        "image": os.path.basename(out_sheet),
        "frame_width": fw * scale,
        "frame_height": fh * scale,
        "frames_per_state": frames_per_state,
        "animations": {
            "idle":   {"row": 0, "frames": 8, "fps": 8,  "loop": True},
            "walk":   {"row": 1, "frames": 8, "fps": 10, "loop": True},
            "sprint": {"row": 2, "frames": 8, "fps": 16, "loop": True},
            "hit":    {"row": 3, "frames": 8, "fps": 22, "loop": False},
            "death":  {"row": 4, "frames": 8, "fps": 14, "loop": False},
        },
    }
    with open(out_meta, "w") as fp:
        json.dump(meta, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_shiny_slime_sheet(
        os.path.join(ASSETS_DIR, "slime_shiny_sheet.png"),
        os.path.join(ASSETS_DIR, "slime_shiny_sheet.json"),
    )
    print("Generated: slime_shiny_sheet.png (8x5 frames), slime_shiny_sheet.json")
