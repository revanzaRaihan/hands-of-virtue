import os
import json
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

COIN_PALETTES = {
    "bronze": {
        "dark":  (118, 62, 34),
        "mid":   (186, 108, 56),
        "light": (235, 168, 104),
        "rim":   (72, 36, 20),
    },
    "silver": {
        "dark":  (110, 122, 138),
        "mid":   (176, 190, 206),
        "light": (236, 244, 252),
        "rim":   (64, 72, 84),
    },
    "gold": {
        "dark":  (162, 112, 24),
        "mid":   (232, 180, 48),
        "light": (255, 236, 132),
        "rim":   (96, 62, 14),
    },
}

SLIME_GOO = (82, 196, 88, 225)
SLIME_HIGHLIGHT = (176, 246, 148, 235)
SLIME_DARK = (38, 118, 56, 220)


def draw_slime_coin_frame(tier, f, total=6):
    w, h = 16, 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    pal = COIN_PALETTES[tier]

    angle = (f / total) * math.tau
    spin_x = max(0.32, abs(math.cos(angle)))
    cx, cy = 7.5, 7.5
    rx = 5.2 * spin_x
    ry = 5.2

    for y in range(h):
        for x in range(w):
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            d2 = dx * dx + dy * dy
            if d2 <= 1.0:
                if d2 >= 0.72:
                    px[x, y] = (*pal["rim"], 255)
                elif d2 >= 0.52:
                    px[x, y] = (*pal["dark"], 255)
                elif dx < -0.15 and dy < -0.15:
                    px[x, y] = (*pal["light"], 255)
                else:
                    px[x, y] = (*pal["mid"], 255)

    if f in (1, 2):
        gx, gy = int(cx - rx * 0.3), int(cy - ry * 0.35)
        if 0 <= gx < w and 0 <= gy < h:
            px[gx, gy] = (255, 255, 255, 255)

    goo_pixels = [
        (int(cx + rx * 0.45), int(cy - ry * 0.55), SLIME_HIGHLIGHT),
        (int(cx + rx * 0.65), int(cy - ry * 0.25), SLIME_GOO),
        (int(cx + rx * 0.55), int(cy + ry * 0.10), SLIME_GOO),
        (int(cx - rx * 0.45), int(cy + ry * 0.55), SLIME_GOO),
        (int(cx - rx * 0.20), int(cy + ry * 0.72), SLIME_DARK),
        (int(cx + rx * 0.15), int(cy + ry * 0.75), SLIME_GOO),
    ]
    drip_y = int(cy + ry + (f % 3))
    if drip_y < h:
        goo_pixels.append((int(cx + rx * 0.2), drip_y, SLIME_GOO))

    for gx, gy, col in goo_pixels:
        if 0 <= gx < w and 0 <= gy < h:
            px[gx, gy] = col

    return img


def generate_slime_coins(out_sheet, out_meta, scale=2):
    tiers = ["bronze", "silver", "gold"]
    frames = 6
    fw, fh = 16, 16

    sheet = Image.new("RGBA", (fw * frames, fh * len(tiers)), (0, 0, 0, 0))
    meta_tiers = {}

    for row, tier in enumerate(tiers):
        for f in range(frames):
            sheet.paste(draw_slime_coin_frame(tier, f, frames), (f * fw, row * fh))
        meta_tiers[tier] = {"row": row, "frames": frames, "fps": 10}

    sheet = sheet.resize(
        (fw * frames * scale, fh * len(tiers) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "tiers": meta_tiers,
        }, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_slime_coins(
        os.path.join(ASSETS_DIR, "slime_coins_sheet.png"),
        os.path.join(ASSETS_DIR, "slime_coins_sheet.json"),
    )
    print("Generated: slime_coins_sheet.png, slime_coins_sheet.json")