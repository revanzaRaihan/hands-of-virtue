import os
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

WOOD_DARK = (32, 22, 18)
WOOD_MID = (64, 44, 34)
WOOD_LIGHT = (98, 70, 50)
GOLD_DARK = (145, 96, 26)
GOLD_MID = (224, 172, 54)
GOLD_LIGHT = (255, 228, 120)
OUTLINE = (16, 12, 12)


def draw_panel(w, h, border_col=GOLD_MID):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    for y in range(h):
        for x in range(w):
            # Rounded corners
            if (x in (0, w - 1) and y in (0, h - 1)):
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
                # Subtle wood grain
                grain = WOOD_MID if (y % 4 != 0) else (56, 38, 30)
                px[x, y] = (*grain, 225)

    # Corner rivets
    for rx, ry in ((3, 3), (w - 4, 3), (3, h - 4), (w - 4, h - 4)):
        px[rx, ry] = (*GOLD_LIGHT, 255)

    return img


def draw_coin_icon():
    img = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 5.5, 5.5
    for y in range(12):
        for x in range(12):
            d = math.hypot(x - cx, y - cy)
            if d <= 5.2:
                if d >= 4.2:
                    px[x, y] = (*OUTLINE, 255)
                elif d >= 3.2:
                    px[x, y] = (*GOLD_DARK, 255)
                elif x < 5 and y < 5:
                    px[x, y] = (*GOLD_LIGHT, 255)
                else:
                    px[x, y] = (*GOLD_MID, 255)
    # Inner shine vertical bar
    for y in range(4, 8):
        px[5, y] = (*GOLD_LIGHT, 255)
    return img


def draw_clock_icon():
    img = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 5.5, 5.5
    for y in range(12):
        for x in range(12):
            d = math.hypot(x - cx, y - cy)
            if d <= 5.2:
                if d >= 4.2:
                    px[x, y] = (*OUTLINE, 255)
                elif d >= 3.3:
                    px[x, y] = (180, 195, 210, 255)
                else:
                    px[x, y] = (235, 240, 248, 255)
    # Clock hands
    for y in range(3, 6):
        px[5, y] = (*OUTLINE, 255)
    for x in range(5, 8):
        px[x, 5] = (*OUTLINE, 255)
    return img


def generate_ui_assets():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    scale = 3

    # Top-left coins/bill panel (76x22 -> 228x66)
    coin_panel = draw_panel(76, 22, GOLD_MID)
    coin_panel.resize((76 * scale, 22 * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_coin_panel.png")
    )

    # Top-center timer/round panel (56x20 -> 168x60)
    timer_panel = draw_panel(56, 20, (165, 180, 195))
    timer_panel.resize((56 * scale, 20 * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_timer_panel.png")
    )

    # Modal panel for Round End / Game Over (140x68 -> 420x204)
    modal_panel = draw_panel(140, 68, GOLD_MID)
    modal_panel.resize((140 * scale, 68 * scale), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_modal_panel.png")
    )

    # Icons (12x12 -> 30x30)
    draw_coin_icon().resize((30, 30), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_coin.png")
    )
    draw_clock_icon().resize((30, 30), Image.Resampling.NEAREST).save(
        os.path.join(ASSETS_DIR, "ui_icon_clock.png")
    )


if __name__ == "__main__":
    generate_ui_assets()
    print("Generated UI sprites in assets/")