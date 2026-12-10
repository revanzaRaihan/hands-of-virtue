import os
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

OUTLINE     = (36, 18, 12, 255)
BORDER_DARK = (118, 62, 28, 255)
BORDER_MID  = (176, 108, 48, 255)
BORDER_HI   = (216, 154, 86, 255)

PAPER_HI    = (248, 224, 186, 255)
PAPER_MAIN  = (236, 200, 154, 255)
PAPER_MID   = (214, 170, 120, 255)
PAPER_SHAD  = (178, 132, 86, 255)

ROLL_HI     = (252, 234, 202, 255)
ROLL_MID    = (228, 188, 140, 255)
ROLL_DARK   = (184, 136, 86, 255)
ROLL_DEEP   = (124, 72, 34, 255)
SHADOW      = (16, 12, 14, 115)

BRASS_HI    = (248, 216, 132, 255)
BRASS_MID   = (198, 146, 66, 255)
BRASS_DARK  = (132, 86, 34, 255)
CRIMSON_MID = (146, 48, 36, 255)
CRIMSON_DARK = (102, 32, 24, 255)


def make_left_roll(h=52):
    w = 18
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    # Drop shadow on left & bottom
    for y in range(4, h):
        px[0, y] = SHADOW
        px[1, y] = SHADOW
    for x in range(2, w):
        px[x, h - 1] = SHADOW
        px[x, h - 2] = SHADOW

    # Rolled wooden/parchment cylinder (x = 2..11)
    for y in range(2, h - 3):
        px[2, y] = OUTLINE
        px[3, y] = BORDER_MID
        px[4, y] = ROLL_MID
        px[5, y] = ROLL_HI
        px[6, y] = ROLL_HI
        px[7, y] = ROLL_MID
        px[8, y] = ROLL_DARK if y % 3 != 0 else ROLL_MID
        px[9, y] = BORDER_MID
        px[10, y] = BORDER_DARK

    # Top & bottom caps of the left roll
    for x in range(4, 10):
        px[x, 0] = OUTLINE
        px[x, 1] = BORDER_MID
        px[x, 2] = ROLL_HI
    px[3, 1] = OUTLINE
    px[10, 1] = OUTLINE

    # Bottom spiral curl
    for x in range(4, 10):
        px[x, h - 3] = OUTLINE
        px[x, h - 4] = BORDER_DARK
    px[5, h - 6] = BORDER_MID
    px[6, h - 6] = ROLL_HI
    px[7, h - 6] = ROLL_HI
    px[8, h - 6] = BORDER_MID
    px[6, h - 5] = BORDER_DARK
    px[7, h - 5] = ROLL_MID

    # Inner parchment edge + dithered shadow (x = 11..17)
    for x in range(11, w):
        px[x, 2] = OUTLINE
        px[x, 3] = BORDER_MID
        px[x, 4] = BORDER_HI
        px[x, h - 5] = PAPER_HI
        px[x, h - 4] = BORDER_DARK
        px[x, h - 3] = OUTLINE

    for y in range(5, h - 5):
        for x in range(11, w):
            dist = x - 11
            if dist == 0:
                px[x, y] = PAPER_SHAD
            elif dist == 1:
                px[x, y] = PAPER_MID if (y % 2 == 0) else PAPER_SHAD
            elif dist == 2:
                px[x, y] = PAPER_MAIN if (y % 2 == 0) else PAPER_MID
            elif dist == 3 and (y % 4 == 0):
                px[x, y] = PAPER_MID
            else:
                px[x, y] = PAPER_MAIN

    # Top-left decorative corner dither
    for dx, dy in ((11, 5), (12, 5), (13, 5), (11, 6), (12, 6), (11, 7)):
        px[dx, dy] = PAPER_SHAD

    return img


def make_mid_slice(h=52):
    w = 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    for x in range(w):
        px[x, 2] = OUTLINE
        px[x, 3] = BORDER_MID
        px[x, 4] = BORDER_HI
        for y in range(5, h - 5):
            px[x, y] = PAPER_MAIN
        px[x, h - 5] = PAPER_HI
        px[x, h - 4] = BORDER_DARK
        px[x, h - 3] = OUTLINE
        px[x, h - 2] = SHADOW
        px[x, h - 1] = SHADOW

    return img


def make_trans_roll(h=76, is_right=False):
    w = 24
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    def sx(s):
        return (w - 1 - s) if is_right else s

    # Spindle occupies structural columns s = 3..14 (12px wide); inner parchment is s = 15..23
    spindle_cols = [sx(s) for s in range(3, 15)]
    sp_left = min(spindle_cols)

    def brass_col(x, x0, x1):
        if x in (x0, x1):
            return OUTLINE
        rel = (x - x0) / max(1.0, float(x1 - x0))
        if rel < 0.28:
            return BRASS_MID
        if rel < 0.52:
            return BRASS_HI
        if rel < 0.78:
            return BRASS_MID
        return BRASS_DARK

    def wood_col(x, x0, x1):
        if x in (x0, x1):
            return OUTLINE
        rel = (x - x0) / max(1.0, float(x1 - x0))
        if rel < 0.35:
            return BORDER_HI
        if rel < 0.68:
            return BORDER_MID
        return BORDER_DARK

    def fill_span(y, s0, s1, fn):
        xs = sorted((sx(s0), sx(s1)))
        for x in range(xs[0], xs[1] + 1):
            px[x, y] = fn(x, xs[0], xs[1])

    # Top and bottom symmetrical turned brass & wood finials (mirror axis y <-> 73 - y)
    for top_y in range(0, 11):
        for y in (top_y, 73 - top_y):
            if top_y == 0:
                fill_span(y, 7, 10, lambda x, a, b: OUTLINE)
            elif top_y == 1:
                fill_span(y, 6, 11, brass_col)
            elif top_y in (2, 3):
                fill_span(y, 4, 13, brass_col)
            elif top_y == 4:
                fill_span(y, 5, 12, lambda x, a, b: OUTLINE)
            elif top_y in (5, 6):
                fill_span(y, 6, 11, wood_col)
            elif top_y == 7:
                fill_span(y, 3, 14, lambda x, a, b: OUTLINE)
            elif top_y in (8, 9):
                fill_span(y, 3, 14, brass_col)
            elif top_y == 10:
                fill_span(y, 3, 14, lambda x, a, b: OUTLINE)

    # Spindle bottom shadow
    for s in range(4, 14):
        px[sx(s), 74] = SHADOW
        px[sx(s), 75] = SHADOW

    # Outer drop shadow beside spindle
    for y in range(9, 73):
        px[sx(1), y] = SHADOW
        px[sx(2), y] = SHADOW

    # Rolled cylinder body (y = 11..62, s = 3..14) with consistent top-left specular highlight
    cyl_ramp = [
        BORDER_MID, ROLL_MID, ROLL_HI, ROLL_HI, ROLL_MID,
        ROLL_MID, ROLL_DARK, BORDER_MID, BORDER_DARK, ROLL_DEEP,
    ]
    for y in range(11, 63):
        px[sp_left, y] = OUTLINE
        px[sp_left + 11, y] = OUTLINE
        seam = (y % 8 == 0)
        for i in range(10):
            col = cyl_ramp[i]
            if seam and i in (4, 5, 6):
                col = ROLL_DARK if col == ROLL_MID else BORDER_MID
            px[sp_left + 1 + i, y] = col

    # Inner parchment sheet emerging from spindle (s = 15..23, y = 10..63)
    for s in range(15, w):
        x = sx(s)
        dist = s - 15
        px[x, 10] = OUTLINE
        px[x, 11] = BORDER_MID
        px[x, 12] = BORDER_HI
        px[x, 13] = PAPER_MID if dist < 2 else PAPER_MAIN
        px[x, 14] = PAPER_MID if dist < 1 else PAPER_MAIN
        px[x, 15] = CRIMSON_DARK if dist < 2 else (CRIMSON_MID if (x % 2 == 0) else BORDER_MID)

        for y in range(16, 58):
            if dist == 0:
                px[x, y] = PAPER_SHAD
            elif dist == 1:
                px[x, y] = PAPER_MID if (y % 2 == 0) else PAPER_SHAD
            elif dist == 2:
                px[x, y] = PAPER_MAIN if (y % 2 == 0) else PAPER_MID
            elif dist == 3 and (y % 3 == 0):
                px[x, y] = PAPER_MID
            elif y in (16, 57) and ((x + y) % 2 == 0):
                px[x, y] = PAPER_MID
            else:
                px[x, y] = PAPER_MAIN

        px[x, 58] = CRIMSON_DARK if dist < 2 else (CRIMSON_MID if (x % 2 == 0) else BORDER_MID)
        px[x, 59] = PAPER_MID if dist < 1 else PAPER_MAIN
        px[x, 60] = PAPER_MID if dist < 2 else PAPER_HI
        px[x, 61] = PAPER_HI
        px[x, 62] = BORDER_DARK
        px[x, 63] = OUTLINE
        px[x, 64] = SHADOW
        px[x, 65] = SHADOW

    return img


def make_trans_mid_slice(h=76):
    w = 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    for x in range(w):
        px[x, 10] = OUTLINE
        px[x, 11] = BORDER_MID
        px[x, 12] = BORDER_HI
        px[x, 13] = PAPER_MAIN
        px[x, 14] = PAPER_MAIN
        px[x, 15] = CRIMSON_MID if (x % 2 == 0) else BORDER_MID

        for y in range(16, 58):
            if y in (16, 57) and ((x + y) % 2 == 0):
                px[x, y] = PAPER_MID
            else:
                px[x, y] = PAPER_MAIN

        px[x, 58] = CRIMSON_MID if (x % 2 == 0) else BORDER_MID
        px[x, 59] = PAPER_MAIN
        px[x, 60] = PAPER_HI
        px[x, 61] = PAPER_HI
        px[x, 62] = BORDER_DARK
        px[x, 63] = OUTLINE
        px[x, 64] = SHADOW
        px[x, 65] = SHADOW

    return img


def generate_scroll_assets(scale=4):
    os.makedirs(ASSETS_DIR, exist_ok=True)
    h = 48

    left = make_left_roll(h)
    right = left.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    mid = make_mid_slice(h)

    left.resize((left.width * scale, h * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_scroll_left.png")
    )
    right.resize((right.width * scale, h * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_scroll_right.png")
    )
    mid.resize((mid.width * scale, h * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_scroll_mid.png")
    )

    th = 76
    t_left = make_trans_roll(th, is_right=False)
    t_right = make_trans_roll(th, is_right=True)
    t_mid = make_trans_mid_slice(th)

    t_left.resize((t_left.width * scale, th * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_trans_scroll_left.png")
    )
    t_right.resize((t_right.width * scale, th * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_trans_scroll_right.png")
    )
    t_mid.resize((t_mid.width * scale, th * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_trans_scroll_mid.png")
    )


if __name__ == "__main__":
    generate_scroll_assets()
    print("Generated: ui_scroll_*.png, ui_trans_scroll_*.png")