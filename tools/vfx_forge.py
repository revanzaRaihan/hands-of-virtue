import os
import json
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")


def draw_star(px, w, h, cx, cy, outer_r, inner_r, points, rot, col):
    for y in range(h):
        for x in range(w):
            dx, dy = x - cx, y - cy
            dist = math.hypot(dx, dy)
            if dist > outer_r:
                continue
            ang = (math.atan2(dy, dx) - rot) % math.tau
            sector = math.tau / (points * 2)
            pos = (ang % (sector * 2)) / sector
            t = pos if pos <= 1.0 else 2.0 - pos
            r_lim = inner_r + (outer_r - inner_r) * (1.0 - t)
            if dist <= r_lim:
                px[x, y] = col


def draw_ring(px, w, h, cx, cy, r, thickness, col):
    for y in range(h):
        for x in range(w):
            dist = math.hypot(x - cx, y - cy)
            if abs(dist - r) <= thickness:
                px[x, y] = col


def draw_dot(px, w, h, cx, cy, r, col):
    for y in range(max(0, int(cy - r - 1)), min(h, int(cy + r + 2))):
        for x in range(max(0, int(cx - r - 1)), min(w, int(cx + r + 2))):
            if math.hypot(x - cx, y - cy) <= r:
                px[x, y] = col


def make_whiff_frame(f, total=6):
    w, h = 32, 32
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    t = f / (total - 1)
    cx, cy = 15.5, 15.5
    alpha = int(255 * (1.0 - t * 0.85))

    # Expanding shockwave ring
    draw_ring(px, w, h, cx, cy, 4.0 + t * 10.5, max(0.6, 1.5 - t), (225, 235, 245, alpha))

    # Central pop star on early frames
    if f < 3:
        r = 6.5 - f * 1.6
        draw_star(px, w, h, cx, cy, r, r * 0.35, 4, 0.3, (255, 255, 255, alpha))

    # 4 speed streaks
    for i in range(4):
        ang = (i / 4.0) * math.tau + 0.4
        dist = 4.0 + t * 10.0
        sx = cx + math.cos(ang) * dist
        sy = cy + math.sin(ang) * dist
        draw_dot(px, w, h, sx, sy, max(0.5, 1.4 - t), (210, 225, 240, alpha))

    return img


def make_hit_frame(f, total=6):
    w, h = 32, 32
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    t = f / (total - 1)
    cx, cy = 15.5, 15.5
    alpha = int(255 * (1.0 - t * 0.8))

    # Sharp impact star flash
    if f < 4:
        outer = 4.0 + f * 3.0
        inner = max(1.0, 3.5 - f * 0.8)
        col = (255, 255, 230, alpha) if f < 2 else (186, 248, 152, alpha)
        draw_star(px, w, h, cx, cy, outer, inner, 6, f * 0.15, col)

    # Flying slime droplets
    angles = [0.2, 1.1, 2.0, 2.9, 3.8, 4.7, 5.5]
    for i, ang in enumerate(angles):
        speed = 9.0 + (i % 3) * 3.0
        dist = 2.5 + t * speed
        dx = cx + math.cos(ang) * dist
        dy = cy + math.sin(ang) * dist + (t * t * 3.0)
        size = max(0.6, (2.1 - t * 1.4) if i % 2 == 0 else (1.5 - t))
        col = (118, 218, 96, alpha) if i % 2 == 0 else (68, 174, 78, alpha)
        draw_dot(px, w, h, dx, dy, size, col)

    return img


def make_kill_frame(f, total=6):
    w, h = 32, 32
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    t = f / (total - 1)
    cx, cy = 15.5, 15.5
    alpha = int(255 * (1.0 - t * 0.75))

    # Golden shockwave ring
    draw_ring(px, w, h, cx, cy, 4.5 + t * 11.5, max(0.7, 2.0 - t * 1.2), (255, 218, 90, alpha))

    # Big burst star
    if f < 4:
        outer = 6.0 + f * 3.2
        inner = max(1.2, 4.5 - f * 1.0)
        col = (255, 252, 210, alpha) if f < 2 else (255, 210, 70, alpha)
        draw_star(px, w, h, cx, cy, outer, inner, 8, f * 0.2, col)

    # Mixed gold + slime splat chunks
    for i in range(10):
        ang = (i / 10.0) * math.tau + 0.15
        dist = 3.0 + t * (10.0 + (i % 3) * 2.2)
        dx = cx + math.cos(ang) * dist
        dy = cy + math.sin(ang) * dist
        size = max(0.7, 2.2 - t * 1.4)
        col = (255, 215, 80, alpha) if i % 3 == 0 else (118, 218, 96, alpha)
        draw_dot(px, w, h, dx, dy, size, col)

    return img


def generate_vfx_sheet(out_sheet, out_meta, scale=3):
    variants = [
        ("whiff", make_whiff_frame, 24),
        ("hit",   make_hit_frame,   22),
        ("kill",  make_kill_frame,  18),
    ]
    frames = 6
    fw, fh = 32, 32

    sheet = Image.new("RGBA", (fw * frames, fh * len(variants)), (0, 0, 0, 0))
    anim_meta = {}

    for row, (name, fn, fps) in enumerate(variants):
        for f in range(frames):
            sheet.paste(fn(f, frames), (f * fw, row * fh))
        anim_meta[name] = {"row": row, "frames": frames, "fps": fps}

    sheet = sheet.resize(
        (fw * frames * scale, fh * len(variants) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "animations": anim_meta,
        }, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_vfx_sheet(
        os.path.join(ASSETS_DIR, "punch_vfx_sheet.png"),
        os.path.join(ASSETS_DIR, "punch_vfx_sheet.json"),
    )
    print("Generated: punch_vfx_sheet.png, punch_vfx_sheet.json")