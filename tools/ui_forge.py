import os
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

WOOD_DARK = (32, 22, 18)
WOOD_MID = (64, 44, 34)
WOOD_LIGHT = (98, 70, 50)
GOLD_DARK = (158, 118, 52)
GOLD_MID = (212, 174, 96)
GOLD_LIGHT = (242, 214, 140)
OUTLINE = (16, 12, 12)


def draw_pill(w, h, fill_col=(62, 52, 42, 215), rim_col=None):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    r = h / 2.0

    for y in range(h):
        for x in range(w):
            if x < r:
                d = math.hypot(x - r, y - (r - 0.5))
            elif x > w - r:
                d = math.hypot(x - (w - r), y - (r - 0.5))
            else:
                d = abs(y - (r - 0.5))

            if d <= r - 0.3:
                if rim_col and d >= r - 1.4:
                    px[x, y] = rim_col
                else:
                    px[x, y] = fill_col
    return img


def draw_panel(w, h, border_col=GOLD_MID):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    for y in range(h):
        for x in range(w):
            if x in (0, w - 1) and y in (0, h - 1):
                continue
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                px[x, y] = (*OUTLINE, 255)
            elif x == 1 or x == w - 2 or y == 1 or y == h - 2:
                px[x, y] = (*border_col, 255)
            elif y == 2:
                px[x, y] = (*WOOD_LIGHT, 235)
            elif y == h - 3:
                px[x, y] = (*WOOD_DARK, 235)
            else:
                grain = WOOD_MID if (y % 4 != 0) else (56, 38, 30)
                px[x, y] = (*grain, 225)

    for rx, ry in ((3, 3), (w - 4, 3), (3, h - 4), (w - 4, h - 4)):
        px[rx, ry] = (*GOLD_LIGHT, 255)

    return img


def draw_coin_icon():
    img = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 6.5, 6.5
    for y in range(14):
        for x in range(14):
            d = math.hypot(x - cx, y - cy)
            if d <= 6.2:
                if d >= 4.6:
                    px[x, y] = (*GOLD_LIGHT, 255)
                elif d >= 3.8:
                    px[x, y] = (*GOLD_DARK, 255)
                else:
                    px[x, y] = (*GOLD_MID, 255)
    for y in range(4, 10):
        px[6, y] = (*GOLD_DARK, 255)
        px[7, y] = (*GOLD_LIGHT, 255)
    return img


def draw_hourglass_icon():
    img = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    px = img.load()
    wood = (138, 92, 52, 255)
    glass = (195, 225, 240, 210)
    sand = (238, 196, 98, 255)
    sand_dark = (196, 148, 56, 255)

    for x in range(2, 10):
        px[x, 0] = (*OUTLINE, 255)
        px[x, 1] = wood
        px[x, 10] = wood
        px[x, 11] = (*OUTLINE, 255)

    rows = [
        (2, 3, 8),
        (3, 3, 8),
        (4, 4, 7),
        (5, 5, 6),
        (6, 5, 6),
        (7, 4, 7),
        (8, 3, 8),
        (9, 3, 8),
    ]
    for y, x0, x1 in rows:
        px[x0 - 1, y] = (*OUTLINE, 255)
        px[x1 + 1, y] = (*OUTLINE, 255)
        for x in range(x0, x1 + 1):
            px[x, y] = glass

    for x in range(4, 8):
        px[x, 3] = sand
    for x in range(4, 8):
        px[x, 4] = sand_dark
    px[5, 5] = sand
    px[6, 6] = sand
    px[5, 7] = sand
    px[6, 7] = sand
    for x in range(4, 8):
        px[x, 8] = sand
    for x in range(3, 9):
        px[x, 9] = sand_dark

    return img


def _add_outline(img):
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + ox, y + oy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                        dst[x, y] = (*OUTLINE, 255)
                        break
    return out


def draw_pouch_icon():
    # 16x16 dark suede drawstring coin pouch with tan cord & gold coins
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()

    suede_dark = (58, 36, 28, 255)
    suede_mid = (92, 58, 44, 255)
    suede_hi = (126, 84, 64, 255)
    cord_hi = (224, 192, 132, 255)
    cord_dark = (162, 126, 74, 255)

    # Top ruffled mouth
    for x in (5, 6, 8, 9, 10):
        px[x, 2] = suede_hi
    for x in range(5, 11):
        px[x, 3] = suede_mid if x != 7 else suede_dark
    for x in range(5, 11):
        px[x, 4] = suede_dark if x in (5, 7, 10) else suede_mid

    # Plump rounded pouch body
    rows = [
        (6, 5, 10),
        (7, 4, 11),
        (8, 3, 12),
        (9, 3, 12),
        (10, 3, 12),
        (11, 3, 12),
        (12, 4, 11),
        (13, 5, 10),
    ]
    for y, x0, x1 in rows:
        for x in range(x0, x1 + 1):
            if x == x0 or x == x1 or y == 13:
                px[x, y] = suede_dark
            elif x <= x0 + 2 and y <= 10:
                px[x, y] = suede_hi
            elif x == 8 and y in (7, 8, 9):
                px[x, y] = suede_dark
            else:
                px[x, y] = suede_mid

    # Tan leather drawstring around neck + hanging laces
    for x in range(5, 11):
        px[x, 5] = cord_hi if x % 2 == 1 else cord_dark
    px[4, 6] = cord_hi
    px[3, 7] = cord_dark
    px[2, 8] = cord_hi
    px[11, 6] = cord_hi
    px[12, 7] = cord_dark

    # Small gold coin resting at bottom-right
    for x in (11, 12, 13):
        px[x, 12] = (*GOLD_LIGHT, 255) if x == 11 else (*GOLD_MID, 255)
        px[x, 13] = (*GOLD_MID, 255) if x == 12 else (*GOLD_DARK, 255)
    px[12, 11] = (*GOLD_LIGHT, 255)

    return _add_outline(img)


def draw_day_icon():
    # 14x14 pixel sun emblem
    img = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 6.5, 6.5

    # Rays
    for rx, ry in ((6, 1), (7, 1), (6, 12), (7, 12), (1, 6), (1, 7), (12, 6), (12, 7),
                   (2, 2), (11, 2), (2, 11), (11, 11)):
        px[rx, ry] = (*GOLD_MID, 255)

    # Core
    for y in range(3, 11):
        for x in range(3, 11):
            d = math.hypot(x - cx, y - cy)
            if d <= 3.6:
                px[x, y] = (*GOLD_LIGHT, 255) if d <= 2.1 else (*GOLD_MID, 255)

    return _add_outline(img)


def draw_back_icon():
    # 14x14 crisp pixel left arrow
    img = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    px = img.load()
    col_hi = (246, 232, 198, 255)
    col_mid = (212, 184, 132, 255)

    for i in range(5):
        px[3 + i, 6 - i] = col_hi
        px[4 + i, 6 - i] = col_hi
        px[3 + i, 7 + i] = col_mid
        px[4 + i, 7 + i] = col_mid

    for x in range(4, 11):
        px[x, 6] = col_hi
        px[x, 7] = col_mid

    return _add_outline(img)


def generate_ui_assets():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    scale = 2

    draw_pill(58, 18, fill_col=(58, 48, 38, 215)).resize(
        (58 * scale, 18 * scale), Image.Resampling.NEAREST
    ).save(os.path.join(ASSETS_DIR, "ui_coin_pill.png"))

    draw_panel(82, 16, (165, 180, 195)).resize(
        (82 * scale, 16 * scale), Image.Resampling.NEAREST
    ).save(os.path.join(ASSETS_DIR, "ui_timer_panel.png"))

    draw_panel(140, 68, GOLD_MID).resize(
        (350, 170), Image.Resampling.NEAREST
    ).save(os.path.join(ASSETS_DIR, "ui_modal_panel.png"))

    draw_coin_icon().resize((22, 22), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_coin.png")
    )
    draw_hourglass_icon().resize((18, 18), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_hourglass.png")
    )
    draw_pouch_icon().resize((32, 32), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_pouch.png")
    )
    draw_day_icon().resize((24, 24), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_day.png")
    )
    draw_back_icon().resize((20, 20), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_back.png")
    )


if __name__ == "__main__":
    generate_ui_assets()
    print("Generated UI sprites in assets/")