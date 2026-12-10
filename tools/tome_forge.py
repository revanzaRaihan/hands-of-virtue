import os
import sys
import json
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

OUTLINE      = (20, 14, 14, 255)
LEATHER_DARK = (54, 24, 20, 255)
LEATHER_MID  = (88, 38, 30, 255)
LEATHER_HI   = (124, 56, 42, 255)

BRASS_DARK   = (126, 88, 34, 255)
BRASS_MID    = (194, 148, 66, 255)
BRASS_HI     = (244, 212, 128, 255)

PAGE_EDGE    = (156, 134, 102, 255)
PAGE_SHAD    = (192, 166, 126, 255)
PAGE_MID     = (224, 200, 158, 255)
PAGE_LIGHT   = (242, 224, 188, 255)
PAGE_HI      = (250, 238, 210, 255)

INK_FAINT    = (176, 148, 112, 255)
INK_MID      = (132, 102, 72, 255)

BAYER_4X4 = [
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
]


def put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def fill_rect(px, w, h, x0, y0, x1, y1, col):
    for y in range(max(0, int(y0)), min(h, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(w, int(x1) + 1)):
            px[x, y] = col


def draw_brass_corner(px, w, h, x, y, flip_x=False, flip_y=False):
    dx = -1 if flip_x else 1
    dy = -1 if flip_y else 1
    for i in range(9):
        for j in range(9):
            if i + j <= 9:
                col = BRASS_DARK if (i == 0 or j == 0 or i + j == 9) else (BRASS_HI if (i + j <= 4) else BRASS_MID)
                put(px, w, h, x + i * dx, y + j * dy, col)
    put(px, w, h, x + 2 * dx, y + 2 * dy, OUTLINE)


def generate_tome_spread(out_path, scale=4):
    w, h = 320, 180
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    bx0, by0, bx1, by1 = 22, 16, 297, 164
    mid_x = w // 2

    # 1. Soft drop shadow underneath the heavy tome
    fill_rect(px, w, h, bx0 + 3, by0 + 4, bx1 + 4, by1 + 5, (10, 8, 10, 145))

    # 2. Outer heavy leather cover
    fill_rect(px, w, h, bx0, by0, bx1, by1, OUTLINE)
    fill_rect(px, w, h, bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, LEATHER_DARK)
    fill_rect(px, w, h, bx0 + 2, by0 + 2, bx1 - 2, by1 - 2, LEATHER_MID)
    fill_rect(px, w, h, bx0 + 3, by0 + 3, bx1 - 3, by0 + 4, LEATHER_HI)

    # Brass corner clasps
    draw_brass_corner(px, w, h, bx0 + 1, by0 + 1, False, False)
    draw_brass_corner(px, w, h, bx1 - 1, by0 + 1, True, False)
    draw_brass_corner(px, w, h, bx0 + 1, by1 - 1, False, True)
    draw_brass_corner(px, w, h, bx1 - 1, by1 - 1, True, True)

    # 3. Stacked page edges (left, right, bottom thickness)
    px0, py0, px1, py1 = bx0 + 8, by0 + 7, bx1 - 8, by1 - 10
    for stack in range(4):
        col = PAGE_EDGE if stack % 2 == 0 else PAGE_SHAD
        fill_rect(px, w, h, px0 - stack, py0 + stack, px1 + stack, py1 + 4 - stack, col)

    # 4. Left & right parchment pages with curved spine shading
    fill_rect(px, w, h, px0, py0, px1, py1, OUTLINE)
    for y in range(py0 + 1, py1):
        for x in range(px0 + 1, px1):
            dist_spine = abs(x - mid_x)
            bayer = BAYER_4X4[y % 4][x % 4] / 16.0

            if dist_spine <= 1:
                col = (72, 52, 38, 255)
            elif dist_spine <= 5:
                col = PAGE_EDGE if (dist_spine < 3 + bayer) else PAGE_SHAD
            elif dist_spine <= 13:
                t = (dist_spine - 5) / 8.0
                col = PAGE_SHAD if t < 0.45 + bayer * 0.25 else PAGE_MID
            elif dist_spine <= 22:
                t = (dist_spine - 13) / 9.0
                col = PAGE_MID if t < 0.55 + bayer * 0.2 else PAGE_LIGHT
            else:
                # Slight edge aging near outer margins
                edge_dist = min(x - px0, px1 - x, y - py0, py1 - y)
                if edge_dist <= 3:
                    col = PAGE_MID if (edge_dist < 2 + bayer) else PAGE_LIGHT
                else:
                    col = PAGE_HI if (y < py0 + 26 and bayer < 0.35) else PAGE_LIGHT
            px[x, y] = col

    # 5. Subtle decorative ink border frame on each page
    for lx0, lx1 in ((px0 + 7, mid_x - 10), (mid_x + 10, px1 - 7)):
        for x in range(lx0, lx1 + 1):
            put(px, w, h, x, py0 + 6, INK_FAINT)
            put(px, w, h, x, py1 - 6, INK_FAINT)
        for y in range(py0 + 6, py1 - 5):
            put(px, w, h, lx0, y, INK_FAINT)
            put(px, w, h, lx1, y, INK_FAINT)
        # Corner ink pips
        for cx, cy in ((lx0, py0 + 6), (lx1, py0 + 6), (lx0, py1 - 6), (lx1, py1 - 6)):
            fill_rect(px, w, h, cx - 1, cy - 1, cx + 1, cy + 1, INK_MID)

    # 6. Spine stitching & leather cap at top/bottom of spine
    for sy in range(py0 + 18, py1 - 16, 22):
        fill_rect(px, w, h, mid_x - 2, sy, mid_x + 2, sy + 1, LEATHER_DARK)
        put(px, w, h, mid_x, sy, BRASS_MID)

    fill_rect(px, w, h, mid_x - 5, by0, mid_x + 5, by0 + 7, LEATHER_DARK)
    fill_rect(px, w, h, mid_x - 3, by0 + 1, mid_x + 3, by0 + 5, BRASS_MID)
    fill_rect(px, w, h, mid_x - 5, by1 - 7, mid_x + 5, by1, LEATHER_DARK)
    fill_rect(px, w, h, mid_x - 3, by1 - 5, mid_x + 3, by1 - 1, BRASS_MID)

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def draw_open_anim_frame(f, total=6):
    w, h = 160, 96
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    t = f / max(1, total - 1)  # 0.0 (closed) -> 1.0 (fully open)
    cx, cy = w // 2, h // 2 + 2

    # Book half-width expands as cover opens
    half_w = int(26 + t * 44)
    half_h = int(22 + t * 18)

    x0, x1 = cx - half_w, cx + half_w
    y0, y1 = cy - half_h, cy + half_h

    # Shadow
    fill_rect(px, w, h, x0 + 2, y0 + 3, x1 + 3, y1 + 4, (10, 8, 10, 130))

    # Leather cover
    fill_rect(px, w, h, x0, y0, x1, y1, OUTLINE)
    fill_rect(px, w, h, x0 + 1, y0 + 1, x1 - 1, y1 - 1, LEATHER_MID)

    if t < 0.25:
        # Closed heavy tome with spine on left & brass emblem in center
        fill_rect(px, w, h, x0 + 1, y0 + 1, x0 + 7, y1 - 1, LEATHER_DARK)
        fill_rect(px, w, h, x0 + 3, y1 - 4, x1 - 2, y1 - 1, PAGE_SHAD)
        # Center gold diamond clasp
        for dy in range(-5, 6):
            span = 5 - abs(dy)
            for dx in range(-span, span + 1):
                put(px, w, h, cx + dx, cy + dy, BRASS_HI if abs(dx) + abs(dy) <= 2 else BRASS_MID)
    else:
        # Opening pages fanning out from spine
        inner_t = (t - 0.25) / 0.75
        fill_rect(px, w, h, x0 + 4, y0 + 4, x1 - 4, y1 - 5, PAGE_LIGHT)
        # Spine crease
        fill_rect(px, w, h, cx - 2, y0 + 4, cx + 2, y1 - 5, PAGE_EDGE)
        fill_rect(px, w, h, cx, y0 + 4, cx, y1 - 5, OUTLINE)

        # Mid-turn flipping page leaf
        if inner_t < 0.85:
            leaf_x = int(cx + (1.0 - inner_t * 1.15) * (half_w - 8))
            lx0, lx1 = min(cx, leaf_x), max(cx, leaf_x)
            fill_rect(px, w, h, lx0, y0 + 3, lx1, y1 - 6, PAGE_HI)
            fill_rect(px, w, h, leaf_x, y0 + 3, leaf_x, y1 - 6, PAGE_SHAD)

        # Brass corners
        for rx, ry in ((x0 + 1, y0 + 1), (x1 - 4, y0 + 1), (x0 + 1, y1 - 4), (x1 - 4, y1 - 4)):
            fill_rect(px, w, h, rx, ry, rx + 3, ry + 3, BRASS_MID)

    return img


def generate_tome_anim(out_sheet, out_meta, scale=4):
    frames = 6
    fw, fh = 160, 96
    sheet = Image.new("RGBA", (fw * frames, fh), (0, 0, 0, 0))

    for f in range(frames):
        sheet.paste(draw_open_anim_frame(f, frames), (f * fw, 0))

    sheet = sheet.resize((fw * frames * scale, fh * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "frames": frames,
            "fps": 12,
        }, fp, indent=2)


def preview_tome():
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    pygame.display.set_caption("Guild Tome Preview [SPACE: replay open]")
    clock = pygame.time.Clock()

    spread = pygame.image.load(os.path.join(ASSETS_DIR, "tome_spread.png")).convert_alpha()
    with open(os.path.join(ASSETS_DIR, "tome_open_sheet.json"), "r") as f:
        meta = json.load(f)
    sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
    fw, fh = meta["frame_width"], meta["frame_height"]
    frames = [sheet.subsurface((i * fw, 0, fw, fh)).copy() for i in range(meta["frames"])]

    idx = 0
    timer = 0.0
    opened = False

    while True:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                idx = 0
                timer = 0.0
                opened = False

        if not opened:
            timer += dt
            if timer >= 1.0 / meta["fps"]:
                timer -= 1.0 / meta["fps"]
                idx += 1
                if idx >= len(frames):
                    opened = True

        screen.fill((26, 18, 16))
        if opened:
            screen.blit(spread, (0, 0))
        else:
            f_img = frames[idx]
            screen.blit(f_img, ((1280 - fw) // 2, (720 - fh) // 2))
        pygame.display.flip()


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_tome_spread(os.path.join(ASSETS_DIR, "tome_spread.png"))
    generate_tome_anim(
        os.path.join(ASSETS_DIR, "tome_open_sheet.png"),
        os.path.join(ASSETS_DIR, "tome_open_sheet.json"),
    )
    print("Generated: tome_spread.png, tome_open_sheet.png, tome_open_sheet.json")
    if "--preview" in sys.argv:
        preview_tome()