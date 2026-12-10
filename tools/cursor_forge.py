import os
import sys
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

INK = (10, 6, 8, 255)

SKIN_RAMP = [
    (12, 7, 10, 255),
    (36, 18, 22, 255),
    (74, 40, 36, 255),
    (122, 74, 58, 255),
    (170, 118, 90, 255),
    (212, 164, 128, 255),
    (242, 212, 178, 255),
]

CUFF_RAMP = [
    (10, 6, 9, 255),
    (28, 16, 16, 255),
    (56, 34, 26, 255),
    (92, 58, 40, 255),
    (132, 88, 60, 255),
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


def pick_ramp(ramp, val, x, y):
    idx_f = max(0.0, min(len(ramp) - 1.001, val * (len(ramp) - 1)))
    i = int(idx_f)
    frac = idx_f - i
    bayer = BAYER_4X4[y & 3][x & 3] / 16.0
    return ramp[min(len(ramp) - 1, i + (1 if frac > bayer else 0))]


def sd_capsule(px, py, ax, ay, bx, by, r):
    pax, pay = px - ax, py - ay
    bax, bay = bx - ax, by - ay
    denom = bax * bax + bay * bay
    h = max(0.0, min(1.0, (pax * bax + pay * bay) / denom)) if denom > 1e-6 else 0.0
    return math.hypot(pax - bax * h, pay - bay * h) - r


def sd_ellipse(px, py, cx, cy, rx, ry):
    return (math.hypot((px - cx) / rx, (py - cy) / ry) - 1.0) * min(rx, ry)


def render_hand_pose(pose_fn, fw=36, fh=36):
    img = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    px = img.load()

    hmap = {}
    for y in range(fw):
        for x in range(fh):
            d, is_cuff = pose_fn(x + 0.5, y + 0.5)
            if d <= 0.0:
                # Smooth dome height from signed distance
                hv = min(1.0, math.sqrt(max(0.0, -d / 5.5)))
                hmap[(x, y)] = (hv, d, is_cuff)

    lx, ly, lz = -0.38, -0.58, 0.72
    for (x, y), (hv, d, is_cuff) in hmap.items():
        if d > -1.05:
            px[x, y] = INK
            continue

        hl = hmap.get((x - 1, y), (0.0, 1.0, False))[0]
        hr = hmap.get((x + 1, y), (0.0, 1.0, False))[0]
        hu = hmap.get((x, y - 1), (0.0, 1.0, False))[0]
        hd = hmap.get((x, y + 1), (0.0, 1.0, False))[0]

        nx, ny, nz = (hl - hr) * 2.4, (hu - hd) * 2.4, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        ndotl = max(0.0, (nx * lx + ny * ly + nz * lz) * inv)
        grain = (value_noise(x * 0.25, y * 0.25) - 0.5) * 0.14
        lum = 0.16 + ndotl * 0.74 + grain

        ramp = CUFF_RAMP if is_cuff else SKIN_RAMP
        px[x, y] = pick_ramp(ramp, lum, x, y)

    return img


def make_clench_pose(t):
    """t=0.0 (open hand) -> t=1.0 (tightly clenched fist)."""
    def pose(x, y):
        # Palm
        d_palm = sd_ellipse(x, y, 18.0, 21.5 + t * 1.0, 7.6 + t * 0.8, 7.2 - t * 0.6)
        # Floating leather cuff
        d_cuff = sd_ellipse(x, y, 18.0, 30.0, 5.8, 2.6)

        # 4 fingers curling inward from open (y~6..14) to clenched knuckles (y~14..16)
        f_xs = [12.0, 16.0, 20.0, 24.0]
        f_lens = [8.5, 10.2, 9.8, 7.6]
        d_fingers = 99.0
        for i, (fx, flen) in enumerate(zip(f_xs, f_lens)):
            base_y = 15.5 + (1.2 if i in (0, 3) else 0.0)
            tip_y = base_y - flen * (1.0 - t * 0.82)
            tip_x = fx + (18.0 - fx) * (0.08 * t)
            r = 2.0 + t * 0.45
            d_f = sd_capsule(x, y, fx, base_y, tip_x, tip_y, r)
            d_fingers = min(d_fingers, d_f)

        # Thumb folding across the front as fist clenches
        th_bx, th_by = 10.5, 22.0
        th_tx = 6.5 + t * 8.5
        th_ty = 16.0 + t * 3.5
        d_thumb = sd_capsule(x, y, th_bx, th_by, th_tx, th_ty, 2.3)

        d_skin = min(d_palm, d_fingers, d_thumb)
        if d_cuff < d_skin and d_cuff <= 0.0:
            return d_cuff, True
        return d_skin, False

    return pose


def make_point_pose(press=0.0):
    """Pointing index finger for UI (tip near top-left x=11, y=5)."""
    def pose(x, y):
        py_off = press * 1.8
        # Palm tilted slightly for pointing
        d_palm = sd_ellipse(x, y, 18.5, 21.5 + py_off, 7.2, 6.8)
        d_cuff = sd_ellipse(x, y, 19.5, 29.8 + py_off, 5.5, 2.5)

        # Extended index finger pointing up-left
        d_index = sd_capsule(x, y, 14.5, 16.5 + py_off, 10.5, 5.5 + py_off, 2.2)

        # Curled middle, ring, pinky fingers
        d_curled = min(
            sd_ellipse(x, y, 19.0, 16.5 + py_off, 2.6, 2.8),
            sd_ellipse(x, y, 22.8, 17.5 + py_off, 2.5, 2.6),
            sd_ellipse(x, y, 25.5, 19.5 + py_off, 2.2, 2.4),
        )

        # Thumb tucked beside palm
        d_thumb = sd_capsule(x, y, 12.0, 22.5 + py_off, 10.0, 17.5 + py_off, 2.2)

        d_skin = min(d_palm, d_index, d_curled, d_thumb)
        if d_cuff < d_skin and d_cuff <= 0.0:
            return d_cuff, True
        return d_skin, False

    return pose


def generate_cursor_sheet(out_sheet, out_meta, scale=2):
    os.makedirs(ASSETS_DIR, exist_ok=True)
    fw, fh = 36, 36
    cols = 4
    rows = 3

    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))

    # Row 0: clench sequence (0=open, 1=curl1, 2=curl2, 3=fist)
    clench_ts = [0.0, 0.36, 0.72, 1.0]
    for c, t in enumerate(clench_ts):
        sheet.paste(render_hand_pose(make_clench_pose(t), fw, fh), (c * fw, 0))

    # Row 1: point UI cursor (0=idle, 1=click/press)
    sheet.paste(render_hand_pose(make_point_pose(0.0), fw, fh), (0, fh))
    sheet.paste(render_hand_pose(make_point_pose(1.0), fw, fh), (fw, fh))

    # Row 2: punch impact (0=windup/fist, 1=smash compressed)
    sheet.paste(render_hand_pose(make_clench_pose(1.0), fw, fh), (0, fh * 2))
    sheet.paste(render_hand_pose(make_clench_pose(1.12), fw, fh), (fw, fh * 2))

    sheet = sheet.resize((fw * cols * scale, fh * rows * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "animations": {
                "clench": {"row": 0, "frames": 4, "fps": 18},
                "point":  {"row": 1, "frames": 2, "fps": 10},
                "punch":  {"row": 2, "frames": 2, "fps": 16},
            },
        }, fp, indent=2)


if __name__ == "__main__":
    generate_cursor_sheet(
        os.path.join(ASSETS_DIR, "cursor_hand_sheet.png"),
        os.path.join(ASSETS_DIR, "cursor_hand_sheet.json"),
    )
    print("Generated: assets/cursor_hand_sheet.png, assets/cursor_hand_sheet.json")