import os
import sys
import json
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

OUTLINE     = (12, 10, 14, 255)
SKY_DARK    = (14, 16, 26, 255)
WALL_DARK   = (26, 24, 32, 255)
WALL_MID    = (38, 34, 44, 255)
WALL_LIGHT  = (52, 46, 58, 255)

GROUND_DARK = (20, 20, 28, 255)
GROUND_MID  = (30, 30, 40, 255)
CURB_LIGHT  = (56, 54, 66, 255)

BIN_DARK    = (34, 42, 48, 255)
BIN_MID     = (56, 68, 76, 255)
BIN_LIGHT   = (86, 102, 112, 255)
BIN_HI      = (124, 142, 152, 255)

BAG_DARK    = (18, 20, 26, 255)
BAG_MID     = (28, 32, 40, 255)
BAG_HI      = (44, 50, 62, 255)

SKIN_OUT    = (28, 16, 16, 255)
SKIN_DARK   = (132, 84, 68, 255)
SKIN_MID    = (184, 128, 104, 255)
SKIN_LIGHT  = (224, 170, 140, 255)
WRIST_BAND  = (72, 48, 38, 255)
WRIST_HI    = (112, 76, 56, 255)

LAMP_GLOW   = (216, 188, 108)
RAIN_COL    = (142, 168, 204, 150)


def put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def fill_rect(px, w, h, x0, y0, x1, y1, col):
    for y in range(max(0, int(y0)), min(h, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(w, int(x1) + 1)):
            px[x, y] = col


def fill_ellipse(px, w, h, cx, cy, rx, ry, col):
    for y in range(max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))):
            if rx > 0 and ry > 0:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    px[x, y] = col


def blend_glow(px, w, h, cx, cy, radius, rgb, max_alpha=75):
    r2 = radius * radius
    for y in range(max(0, int(cy - radius)), min(h, int(cy + radius) + 1)):
        for x in range(max(0, int(cx - radius)), min(w, int(cx + radius) + 1)):
            d2 = (x - cx) ** 2 + (y - cy) ** 2
            if d2 < r2:
                t = 1.0 - math.sqrt(d2) / radius
                bayer = BAYER_4X4[y % 4][x % 4] / 16.0
                if t * t > bayer * 0.65:
                    a = (t ** 1.7) * (max_alpha / 255.0)
                    br, bg, bb, ba = px[x, y]
                    nr = min(255, int(br + rgb[0] * a))
                    ng = min(255, int(bg + rgb[1] * a))
                    nb = min(255, int(bb + rgb[2] * a))
                    px[x, y] = (nr, ng, nb, ba)


def draw_slumped_hand(px, w, h, cx, cy, flip=1, shiver_y=0, tap=0):
    """Draws a single disembodied pixel-art hand resting glumly on the ground."""
    y0 = cy + shiver_y

    # Ground contact shadow
    fill_ellipse(px, w, h, cx, cy + 7, 13, 4, (10, 10, 16, 255))

    # Torn wrist cuff / stump
    wx = cx - flip * 10
    fill_ellipse(px, w, h, wx, y0 - 1, 5.2, 4.5, OUTLINE)
    fill_ellipse(px, w, h, wx, y0 - 1, 4.0, 3.4, WRIST_BAND)
    fill_rect(px, w, h, wx - 1, y0 - 3, wx + 1, y0 - 1, WRIST_HI)

    # Palm / back of hand
    fill_ellipse(px, w, h, cx, y0, 9.2, 6.2, SKIN_OUT)
    fill_ellipse(px, w, h, cx, y0, 8.0, 5.1, SKIN_DARK)
    fill_ellipse(px, w, h, cx - flip * 1, y0 - 1, 6.8, 4.0, SKIN_MID)
    fill_ellipse(px, w, h, cx - flip * 2, y0 - 2.2, 4.2, 2.0, SKIN_LIGHT)

    # Knuckle bumps
    for k in range(3):
        kx = cx + flip * (3 + k * 2)
        ky = y0 - 2 + k
        put(px, w, h, kx, ky, SKIN_LIGHT)

    # Curled fingers resting on pavement
    fingers = [
        (7, 2, 0),
        (10, 3, tap),
        (12, 4, 0),
        (9, 5, 0),
    ]
    for fx_off, fy_off, f_lift in fingers:
        fx = cx + flip * fx_off
        fy = y0 + fy_off - f_lift
        fill_ellipse(px, w, h, fx, fy, 3.0, 2.2, SKIN_OUT)
        fill_ellipse(px, w, h, fx, fy, 2.0, 1.4, SKIN_MID)
        put(px, w, h, fx - flip, fy - 1, SKIN_LIGHT)

    # Thumb tucked slightly inward
    tx = cx + flip * 2
    ty = y0 + 5
    fill_ellipse(px, w, h, tx, ty, 3.2, 2.0, SKIN_OUT)
    fill_ellipse(px, w, h, tx, ty, 2.2, 1.2, SKIN_MID)


def draw_alley_frame(f, total=6):
    w, h = 320, 180
    img = Image.new("RGBA", (w, h), SKY_DARK)
    px = img.load()

    # 1. Gloomy alley brick wall
    fill_rect(px, w, h, 0, 20, w - 1, 126, WALL_DARK)
    for row_i, by in enumerate(range(22, 125, 8)):
        offset = 0 if row_i % 2 == 0 else 9
        for bx in range(-9 + offset, w, 18):
            col = WALL_MID if (bx + by) % 5 != 0 else WALL_LIGHT
            fill_rect(px, w, h, bx + 1, by + 1, bx + 16, by + 6, col)

    # Dark alley doorway recess on far left
    fill_rect(px, w, h, 12, 46, 54, 126, (14, 12, 18, 255))
    fill_rect(px, w, h, 10, 44, 56, 46, WALL_LIGHT)

    # 2. Streetlamp mounted on wall (right-top)
    lx, ly = 248, 36
    fill_rect(px, w, h, lx + 8, 20, lx + 11, ly + 4, OUTLINE)
    fill_rect(px, w, h, lx - 4, ly, lx + 10, ly + 2, OUTLINE)
    fill_rect(px, w, h, lx - 6, ly + 2, lx + 2, ly + 4, BIN_MID)
    flicker_on = (f != 4)
    bulb_col = (255, 242, 188, 255) if flicker_on else (168, 146, 94, 255)
    fill_rect(px, w, h, lx - 4, ly + 4, lx, ly + 7, bulb_col)

    # 3. Curb & wet alley ground
    fill_rect(px, w, h, 0, 124, w - 1, 127, OUTLINE)
    fill_rect(px, w, h, 0, 125, w - 1, 126, CURB_LIGHT)
    fill_rect(px, w, h, 0, 128, w - 1, h - 1, GROUND_DARK)
    for gy in range(132, h, 9):
        fill_rect(px, w, h, 0, gy, w - 1, gy + 1, GROUND_MID)

    # Wet puddle on the right
    fill_ellipse(px, w, h, 244, 152, 34, 8, (24, 30, 44, 255))
    fill_ellipse(px, w, h, 244, 152, 26, 5, (34, 44, 62, 255))
    # Animated rain ripple in puddle
    rip_r = 3 + (f % 3) * 4
    for deg in range(0, 360, 20):
        rad = math.radians(deg)
        put(px, w, h, 244 + math.cos(rad) * rip_r, 152 + math.sin(rad) * (rip_r * 0.35), (86, 108, 138, 255))

    # 4. Garbage bag leaning on left of trash bin
    fill_ellipse(px, w, h, 96, 130, 16, 13, OUTLINE)
    fill_ellipse(px, w, h, 96, 130, 14, 11, BAG_DARK)
    fill_ellipse(px, w, h, 94, 128, 10, 8, BAG_MID)
    fill_rect(px, w, h, 92, 115, 98, 119, BAG_MID)
    put(px, w, h, 90, 125, BAG_HI)
    put(px, w, h, 91, 124, BAG_HI)

    # 5. Dented metal trash bin (center-left)
    bx0, by0, bx1, by1 = 112, 82, 154, 142
    fill_ellipse(px, w, h, 133, 143, 24, 5, (10, 10, 14, 255))
    fill_rect(px, w, h, bx0 - 1, by0 - 1, bx1 + 1, by1 + 1, OUTLINE)
    fill_rect(px, w, h, bx0, by0, bx1, by1, BIN_DARK)
    fill_rect(px, w, h, bx0 + 2, by0, bx1 - 6, by1, BIN_MID)
    fill_rect(px, w, h, bx0 + 5, by0, bx0 + 13, by1, BIN_LIGHT)

    # Vertical ridges on metal bin
    for rx in range(bx0 + 4, bx1 - 2, 7):
        fill_rect(px, w, h, rx, by0 + 4, rx + 1, by1 - 3, BIN_DARK)
        fill_rect(px, w, h, rx + 2, by0 + 4, rx + 2, by1 - 3, BIN_HI)

    # Askew metal lid on top
    for i in range(46):
        lx_p = bx0 - 3 + i
        ly_p = by0 - 4 + (i // 10)
        fill_rect(px, w, h, lx_p, ly_p, lx_p, ly_p + 4, OUTLINE)
        fill_rect(px, w, h, lx_p, ly_p + 1, lx_p, ly_p + 3, BIN_LIGHT if i < 24 else BIN_MID)
    # Lid handle
    fill_rect(px, w, h, 129, by0 - 8, 137, by0 - 5, OUTLINE)
    fill_rect(px, w, h, 130, by0 - 7, 136, by0 - 6, BIN_HI)

    # 6. Just the two hands sitting glumly beside the trash bin
    shiver_l = 1 if f in (2, 3) else 0
    shiver_r = 1 if f in (3, 4) else 0
    tap_r = 1 if f in (1, 5) else 0

    draw_slumped_hand(px, w, h, 174, 140, flip=1, shiver_y=shiver_l, tap=0)
    draw_slumped_hand(px, w, h, 206, 143, flip=-1, shiver_y=shiver_r, tap=tap_r)

    # 7. Dim streetlamp light cone
    blend_glow(px, w, h, lx - 2, ly + 8, 72, LAMP_GLOW, max_alpha=68 if flicker_on else 42)
    blend_glow(px, w, h, 192, 138, 48, LAMP_GLOW, max_alpha=32 if flicker_on else 18)

    # 8. Slanted falling rain streaks
    rng = random.Random(700 + f * 31)
    for _ in range(42):
        rx = rng.randint(6, w - 6)
        ry = rng.randint(4, h - 14)
        for k in range(5):
            px_r, py_r = rx - k // 2, ry + k
            if 0 <= px_r < w and 0 <= py_r < h:
                br, bg, bb, ba = px[px_r, py_r]
                px[px_r, py_r] = (
                    min(255, int(br * 0.6 + RAIN_COL[0] * 0.4)),
                    min(255, int(bg * 0.6 + RAIN_COL[1] * 0.4)),
                    min(255, int(bb * 0.6 + RAIN_COL[2] * 0.4)),
                    255,
                )

    return img


def generate_gameover_sheet(out_sheet, out_meta, scale=4):
    os.makedirs(ASSETS_DIR, exist_ok=True)
    frames = 6
    cols, rows = 3, 2
    fw, fh = 320, 180

    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for f in range(frames):
        c = f % cols
        r = f // cols
        sheet.paste(draw_alley_frame(f, frames), (c * fw, r * fh))

    sheet = sheet.resize((fw * cols * scale, fh * rows * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "cols": cols,
            "rows": rows,
            "frames": frames,
            "fps": 5,
        }, fp, indent=2)


def preview_gameover():
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    pygame.display.set_caption("Game Over Alley Preview")
    clock = pygame.time.Clock()

    with open(os.path.join(ASSETS_DIR, "gameover_alley_sheet.json"), "r") as f:
        meta = json.load(f)
    sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
    fw, fh = meta["frame_width"], meta["frame_height"]
    cols = meta["cols"]
    frames = [
        sheet.subsurface(((i % cols) * fw, (i // cols) * fh, fw, fh)).copy()
        for i in range(meta["frames"])
    ]

    idx = 0
    timer = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
        timer += dt
        if timer >= 1.0 / meta["fps"]:
            timer -= 1.0 / meta["fps"]
            idx = (idx + 1) % len(frames)
        screen.blit(frames[idx], (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    generate_gameover_sheet(
        os.path.join(ASSETS_DIR, "gameover_alley_sheet.png"),
        os.path.join(ASSETS_DIR, "gameover_alley_sheet.json"),
    )
    print("Generated: gameover_alley_sheet.png, gameover_alley_sheet.json")
    if "--preview" in sys.argv:
        preview_gameover()