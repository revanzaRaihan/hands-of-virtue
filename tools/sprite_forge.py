import os
import json
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]

SLIME_PALETTE = [
    (22, 72, 48),    # Deep shadow
    (40, 120, 62),   # Shadow
    (68, 174, 78),   # Base green
    (118, 218, 96),  # Lit green
    (186, 248, 152), # Specular highlight
]

HIT_PALETTE = [
    (140, 180, 150),
    (190, 230, 200),
    (230, 250, 235),
    (255, 255, 255),
]

LIGHT_DIR = (-0.55, -0.65, 0.52)


def dither_pick(val, palette, x, y, strength=0.14):
    val = max(0.0, min(0.999, val))
    threshold = (BAYER_4X4[y % 4][x % 4] / 16.0 - 0.5) * strength
    idx = int(max(0.0, min(0.999, val + threshold)) * len(palette))
    return palette[idx]


def apply_outline(img, dark_col=(14, 42, 30), lit_col=(48, 112, 62)):
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()

    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                neighbors = []
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                        neighbors.append((dx, dy))
                if neighbors:
                    is_lit = any(dx > 0 or dy > 0 for dx, dy in neighbors)
                    col = lit_col if is_lit else dark_col
                    dst[x, y] = (*col, 255)
    return out


def draw_slime_frame(state, f, total_frames=8):
    w, h = 32, 32
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    t = f / total_frames
    phase = t * math.tau

    # Default parameters
    cx, cy = 16.0, 22.0
    rx, ry = 8.5, 6.5
    jump_y = 0.0
    tilt = 0.0
    eye_style = "normal"
    palette = SLIME_PALETTE
    alpha = 255

    if state == "idle":
        squash = math.sin(phase) * 0.12
        rx *= 1.0 + squash
        ry *= 1.0 - squash
        cy += squash * 2.0

    elif state == "walk":
        hop = max(0.0, math.sin(phase))
        jump_y = -hop * 5.0
        stretch = math.sin(phase) * 0.22
        rx *= 1.0 - stretch * 0.7
        ry *= 1.0 + stretch
        tilt = 0.12

    elif state == "sprint":
        hop = abs(math.sin(phase * 2.0))
        jump_y = -hop * 6.5
        stretch = (hop - 0.5) * 0.45
        rx *= 1.0 - stretch * 0.6
        ry *= 1.0 + stretch
        tilt = 0.28
        eye_style = "panic"

    elif state == "hit":
        # Heavy squash + white flash on early frames
        impact = math.sin(t * math.pi)
        rx *= 1.0 + impact * 0.42
        ry *= 1.0 - impact * 0.38
        cy += impact * 2.5
        cx -= impact * 2.0
        eye_style = "hurt"
        if f in (0, 1, 2):
            palette = HIT_PALETTE

    elif state == "death":
        # Flatten into puddle and dissolve
        rx *= 1.0 + t * 0.75
        ry *= max(0.18, 1.0 - t * 0.85)
        cy += t * 4.5
        eye_style = "dead"
        alpha = int(255 * max(0.0, 1.0 - max(0.0, (t - 0.45) / 0.55)))

    cy += jump_y

    # Ground shadow
    if alpha > 40:
        sh_rx = rx * (1.0 - abs(jump_y) * 0.04)
        sh_ry = 2.5
        sh_y = 26.5
        for y in range(23, 30):
            for x in range(4, 28):
                if ((x - cx) / max(1.0, sh_rx)) ** 2 + ((y - sh_y) / sh_ry) ** 2 <= 1.0:
                    px[x, y] = (18, 42, 30, int(90 * (alpha / 255.0)))

    # Shaded slime body (flat-bottom dome)
    for y in range(h):
        for x in range(w):
            dx = (x - cx - (cy - y) * tilt) / max(0.5, rx)
            dy = (y - cy) / max(0.5, ry)
            # Flatten bottom slightly
            if dy > 0:
                dy *= 1.45
            d2 = dx * dx + dy * dy
            if d2 <= 1.0:
                nz = math.sqrt(max(0.0, 1.0 - d2))
                diff = max(0.0, dx * LIGHT_DIR[0] + dy * LIGHT_DIR[1] + nz * LIGHT_DIR[2])
                rim = (1.0 - nz) ** 2.5 * 0.28
                val = 0.14 + diff * 0.78 + rim
                # Glossy specular dot on top-left
                if math.hypot(dx + 0.38, dy + 0.42) < 0.24:
                    val = 0.98
                col = dither_pick(val, palette, x, y, strength=0.14)
                px[x, y] = (*col, alpha)

    # Death droplets
    if state == "death" and f >= 2:
        for i in range(5):
            ang = (i / 5.0) * math.tau + 0.4
            dist = rx * (0.6 + t * 0.7)
            dx = int(cx + math.cos(ang) * dist)
            dy = int(cy - 2 + math.sin(ang) * (dist * 0.35) - (1.0 - t) * 4)
            if 1 <= dx < w - 1 and 1 <= dy < h - 1 and alpha > 20:
                px[dx, dy] = (*SLIME_PALETTE[3], alpha)

    if alpha > 30:
        img = apply_outline(img)
        px = img.load()

    # Eyes (facing right by default)
    if state != "death" or f < 3:
        ex1, ex2 = int(cx + 1), int(cx + 5)
        ey = int(cy - ry * 0.22)
        eye_col = (16, 24, 22, alpha)
        shine = (255, 255, 255, alpha)

        for ex in (ex1, ex2):
            if 1 <= ex < w - 1 and 1 <= ey < h - 1:
                if eye_style == "normal":
                    px[ex, ey] = eye_col
                    px[ex, ey + 1] = eye_col
                    px[ex, ey - 1] = shine if ex == ex1 else eye_col
                elif eye_style == "panic":
                    # Wide white eyes with tiny pupil
                    for ox in (-1, 0):
                        for oy in (-1, 0, 1):
                            if 0 <= ex + ox < w and 0 <= ey + oy < h:
                                px[ex + ox, ey + oy] = shine
                    px[ex, ey] = eye_col
                elif eye_style == "hurt":
                    # X / squint eyes
                    px[ex, ey] = eye_col
                    px[ex - 1, ey - 1] = eye_col
                    px[ex - 1, ey + 1] = eye_col
                elif eye_style == "dead":
                    px[ex, ey] = eye_col
                    px[ex - 1, ey] = eye_col

    return img


def generate_slime_sheet(out_sheet, out_meta, scale=3):
    states = ["idle", "walk", "sprint", "hit", "death"]
    frames_per_state = 8
    fw, fh = 32, 32

    sheet = Image.new("RGBA", (fw * frames_per_state, fh * len(states)), (0, 0, 0, 0))

    for row, state in enumerate(states):
        for f in range(frames_per_state):
            frame = draw_slime_frame(state, f, frames_per_state)
            sheet.paste(frame, (f * fw, row * fh))

    sheet = sheet.resize(
        (fw * frames_per_state * scale, fh * len(states) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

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
    generate_slime_sheet(
        os.path.join(ASSETS_DIR, "slime_sheet.png"),
        os.path.join(ASSETS_DIR, "slime_sheet.json"),
    )
    print("Generated: slime_sheet.png (8x5 frames), slime_sheet.json")