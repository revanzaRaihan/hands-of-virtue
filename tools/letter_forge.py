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

OUTLINE      = (32, 22, 16, 255)
PAPER_HI     = (244, 232, 202, 255)
PAPER_MAIN   = (232, 214, 178, 255)
PAPER_MID    = (212, 190, 150, 255)
PAPER_AGE    = (186, 158, 116, 255)
PAPER_DARK   = (154, 124, 86, 255)

CREASE_DARK  = (176, 148, 108, 255)
CREASE_HI    = (248, 238, 212, 255)

WAX_OUT      = (58, 16, 14, 255)
WAX_DARK     = (124, 28, 24, 255)
WAX_MID      = (168, 42, 34, 255)
WAX_HI       = (216, 78, 62, 255)

SKIN_OUT     = (28, 16, 16, 255)
SKIN_DARK    = (142, 92, 72, 255)
SKIN_MID     = (194, 138, 112, 255)
SKIN_LIGHT   = (232, 180, 148, 255)
NAIL_COL     = (244, 212, 192, 255)
CUFF_DARK    = (54, 34, 26, 255)
CUFF_MID     = (88, 56, 40, 255)
CUFF_HI      = (126, 86, 62, 255)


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


def generate_letter_parchment(out_path, scale=4):
    # Tall vintage deed proportions (136 x 154 -> 544 x 616)
    w, h = 136, 154
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(1768)

    # Irregular deckled edges
    top_edge = [2 + rng.randint(0, 1) for _ in range(w)]
    bot_edge = [h - 3 - rng.randint(0, 1) for _ in range(w)]
    left_edge = [2 + rng.randint(0, 1) for _ in range(h)]
    right_edge = [w - 3 - rng.randint(0, 1) for _ in range(h)]

    # Smooth edges slightly
    for i in range(1, w - 1):
        if i % 7 == 0:
            top_edge[i] = min(top_edge[i - 1], top_edge[i])
            bot_edge[i] = max(bot_edge[i - 1], bot_edge[i])

    # Age stain blobs
    stains = [
        (16, 22, 22, 18),
        (120, 18, 20, 24),
        (18, 134, 26, 20),
        (114, 138, 24, 18),
        (12, 80, 14, 26),
        (124, 72, 16, 22),
    ]

    for y in range(h):
        for x in range(w):
            if y < top_edge[x] or y > bot_edge[x] or x < left_edge[y] or x > right_edge[y]:
                continue

            # Border outline
            if (
                y == top_edge[x]
                or y == bot_edge[x]
                or x == left_edge[y]
                or x == right_edge[y]
            ):
                px[x, y] = OUTLINE
                continue

            bayer = BAYER_4X4[y % 4][x % 4] / 16.0
            edge_dist = min(x - left_edge[y], right_edge[y] - x, y - top_edge[x], bot_edge[x] - y)

            # Compute stain intensity
            stain = 0.0
            for sx, sy, srx, sry in stains:
                d = math.hypot((x - sx) / srx, (y - sy) / sry)
                if d < 1.0:
                    stain = max(stain, 1.0 - d)

            # Base aged parchment tone
            if edge_dist <= 2:
                col = PAPER_DARK if bayer < 0.65 else PAPER_AGE
            elif edge_dist <= 6 or stain > 0.45:
                col = PAPER_AGE if bayer < 0.55 else PAPER_MID
            elif edge_dist <= 11 or stain > 0.2:
                col = PAPER_MID if bayer < 0.45 else PAPER_MAIN
            else:
                col = PAPER_HI if bayer < 0.25 else PAPER_MAIN

            px[x, y] = col

    # Horizontal fold creases (like a letter folded in thirds)
    for fy in (52, 102):
        for x in range(left_edge[fy] + 2, right_edge[fy] - 1):
            if (x + fy) % 3 != 0:
                px[x, fy] = CREASE_DARK
            px[x, fy + 1] = CREASE_HI

    # Vertical center fold crease
    fx = w // 2
    for y in range(top_edge[fx] + 2, bot_edge[fx] - 1):
        if y % 3 != 0:
            px[fx, y] = CREASE_DARK
        px[fx + 1, y] = CREASE_HI

    # Faint embossed guild crest at top-center-left (matching the vintage stamp vibe)
    cx, cy = 44, 18
    for y in range(cy - 10, cy + 11):
        for x in range(cx - 10, cx + 11):
            d = math.hypot(x - cx, y - cy)
            if 7.5 <= d <= 9.2:
                px[x, y] = CREASE_DARK if y < cy else CREASE_HI
            elif 4.5 <= d <= 5.8:
                px[x, y] = CREASE_HI if y < cy else CREASE_DARK
    fill_rect(px, w, h, cx - 2, cy - 2, cx + 2, cy + 2, CREASE_DARK)

    # Faint ruled ink guide lines across the middle body
    for ly in range(44, 114, 9):
        for x in range(14, w - 14):
            if x % 2 == 0 and px[x, ly][3] > 0:
                r, g, b, a = px[x, ly]
                px[x, ly] = (max(0, r - 14), max(0, g - 14), max(0, b - 12), a)

    # Bottom-right heavy red wax seal
    wx, wy = 114, 130
    # Slight shadow under wax
    fill_ellipse(px, w, h, wx + 1, wy + 2, 12.5, 11.5, (124, 98, 68, 255))
    # Organic wax rim
    fill_ellipse(px, w, h, wx, wy, 12.0, 11.0, WAX_OUT)
    fill_ellipse(px, w, h, wx + 3, wy + 2, 9.0, 8.5, WAX_OUT)
    fill_ellipse(px, w, h, wx, wy, 10.8, 9.8, WAX_DARK)
    fill_ellipse(px, w, h, wx + 2, wy + 1, 8.2, 7.6, WAX_DARK)
    fill_ellipse(px, w, h, wx - 1, wy - 1, 9.2, 8.4, WAX_MID)
    # Raised inner stamp ring
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        sx = wx - 1 + math.cos(rad) * 6.0
        sy = wy - 1 + math.sin(rad) * 5.5
        put(px, w, h, sx, sy, WAX_HI if deg > 180 else WAX_DARK)
    # Center emblem on wax
    fill_ellipse(px, w, h, wx - 1, wy - 1, 3.0, 3.0, WAX_DARK)
    put(px, w, h, wx - 2, wy - 2, WAX_HI)
    put(px, w, h, wx - 1, wy - 2, WAX_HI)

    # Tiny ink blots for authenticity
    for ix, iy in ((22, 26), (118, 40), (30, 124)):
        put(px, w, h, ix, iy, (54, 38, 28, 255))

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_holding_hands(out_left, out_right, scale=4):
    # Left hand gripping the left edge of the letter (thumb on front, palm/cuff coming from bottom-left)
    w, h = 44, 48
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    # Wrist / leather cuff entering from bottom-left
    for y in range(28, h):
        for x in range(0, 22):
            if x + (y - 28) * 0.4 < 20:
                col = CUFF_DARK if (x < 3 or y > h - 3) else (CUFF_HI if x > 12 else CUFF_MID)
                px[x, y] = col
    # Cuff border
    for y in range(28, h):
        px[0, y] = OUTLINE
        edge_x = int(20 - (y - 28) * 0.4)
        if 0 <= edge_x < w:
            px[edge_x, y] = OUTLINE

    # Side of palm hugging the paper edge
    fill_ellipse(px, w, h, 14, 24, 11.5, 13.5, SKIN_OUT)
    fill_ellipse(px, w, h, 14, 24, 10.2, 12.2, SKIN_DARK)
    fill_ellipse(px, w, h, 15, 23, 8.8, 10.6, SKIN_MID)
    fill_ellipse(px, w, h, 16, 20, 5.2, 6.2, SKIN_LIGHT)

    # Thumb reaching inward over the front of the parchment
    # Contact shadow under thumb
    fill_ellipse(px, w, h, 27, 23, 12.0, 6.0, (42, 28, 18, 115))

    # Thumb body
    fill_ellipse(px, w, h, 26, 20, 12.5, 6.2, SKIN_OUT)
    fill_ellipse(px, w, h, 26, 20, 11.2, 5.0, SKIN_DARK)
    fill_ellipse(px, w, h, 26, 19, 10.2, 4.0, SKIN_MID)
    fill_ellipse(px, w, h, 25, 18, 7.2, 2.2, SKIN_LIGHT)

    # Thumbnail on tip of thumb
    fill_ellipse(px, w, h, 34, 19, 3.2, 2.4, SKIN_DARK)
    fill_ellipse(px, w, h, 34, 19, 2.4, 1.7, NAIL_COL)

    # Subtle knuckle crease on thumb
    for dy in (-1, 0, 1):
        put(px, w, h, 25, 19 + dy, SKIN_DARK)

    # Index finger peeking slightly behind top edge of thumb
    fill_ellipse(px, w, h, 22, 12, 6.5, 3.8, SKIN_OUT)
    fill_ellipse(px, w, h, 22, 12, 5.2, 2.6, SKIN_DARK)
    fill_ellipse(px, w, h, 22, 11, 4.0, 1.8, SKIN_MID)

    left_scaled = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    left_scaled.save(out_left)

    right_scaled = left_scaled.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    right_scaled.save(out_right)


def preview_letter():
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    pygame.display.set_caption("Vintage Letter & Hands Preview")
    clock = pygame.time.Clock()

    letter = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_parchment.png")).convert_alpha()
    hand_l = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_hand_l.png")).convert_alpha()
    hand_r = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_hand_r.png")).convert_alpha()

    lx = (1280 - letter.get_width()) // 2
    ly = (720 - letter.get_height()) // 2

    while True:
        clock.tick(60)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
        screen.fill((22, 18, 16))
        screen.blit(letter, (lx, ly))
        screen.blit(hand_l, (lx - 72, ly + 250))
        screen.blit(hand_r, (lx + letter.get_width() - hand_r.get_width() + 72, ly + 250))
        pygame.display.flip()


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_letter_parchment(os.path.join(ASSETS_DIR, "ui_letter_parchment.png"))
    generate_holding_hands(
        os.path.join(ASSETS_DIR, "ui_letter_hand_l.png"),
        os.path.join(ASSETS_DIR, "ui_letter_hand_r.png"),
    )
    print("Generated: ui_letter_parchment.png, ui_letter_hand_l.png, ui_letter_hand_r.png")
    if "--preview" in sys.argv:
        preview_letter()