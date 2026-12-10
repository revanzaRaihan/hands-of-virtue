import os
import math
import random
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")


def put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def fill_ellipse(px, w, h, cx, cy, rx, ry, col):
    for y in range(max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))):
            if rx > 0 and ry > 0:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    px[x, y] = col


def generate_moon(out_path, scale=4):
    w, h = 24, 24
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 11.5, 11.5

    # Soft outer pixel halo
    fill_ellipse(px, w, h, cx, cy, 10.5, 10.5, (210, 224, 255, 32))
    fill_ellipse(px, w, h, cx, cy, 8.8, 8.8, (226, 236, 255, 65))

    # Moon body
    fill_ellipse(px, w, h, cx, cy, 7.2, 7.2, (222, 228, 240, 255))
    fill_ellipse(px, w, h, cx - 1.0, cy - 1.0, 5.8, 5.8, (246, 248, 255, 255))

    # Pixel craters
    fill_ellipse(px, w, h, cx + 2.2, cy - 1.2, 1.8, 1.8, (186, 196, 216, 255))
    fill_ellipse(px, w, h, cx - 2.0, cy + 2.2, 1.4, 1.4, (192, 202, 222, 255))
    fill_ellipse(px, w, h, cx + 1.0, cy + 3.0, 1.0, 1.0, (198, 208, 226, 255))

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_sun(out_path, scale=4):
    w, h = 36, 36
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 17.5, 17.5

    # Stepped warm glow rings
    fill_ellipse(px, w, h, cx, cy, 16.5, 16.5, (255, 164, 68, 36))
    fill_ellipse(px, w, h, cx, cy, 13.5, 13.5, (255, 194, 86, 72))
    fill_ellipse(px, w, h, cx, cy, 10.5, 10.5, (255, 220, 110, 135))

    # Sun core
    fill_ellipse(px, w, h, cx, cy, 8.2, 8.2, (255, 214, 84, 255))
    fill_ellipse(px, w, h, cx - 0.6, cy - 0.6, 6.5, 6.5, (255, 244, 164, 255))
    fill_ellipse(px, w, h, cx - 1.2, cy - 1.2, 3.8, 3.8, (255, 254, 232, 255))

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_stars(out_path, scale=4):
    w, h = 320, 120
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(42)

    for _ in range(95):
        sx = rng.randint(4, w - 5)
        sy = rng.randint(4, h - 10)
        kind = rng.random()
        if kind < 0.65:
            put(px, w, h, sx, sy, (235, 242, 255, rng.randint(140, 230)))
        elif kind < 0.9:
            put(px, w, h, sx, sy, (255, 248, 220, 255))
            put(px, w, h, sx + 1, sy, (210, 224, 255, 140))
        else:
            # 4-point pixel sparkle star
            put(px, w, h, sx, sy, (255, 255, 245, 255))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                put(px, w, h, sx + ox, sy + oy, (210, 228, 255, 160))

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_clouds(out_path, scale=4):
    w, h = 320, 90
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    clusters = [
        (46, 34, 1.0),
        (142, 24, 1.25),
        (248, 38, 1.1),
        (296, 22, 0.8),
    ]
    for cx, cy, s in clusters:
        puffs = [
            (-14 * s, 4 * s, 10 * s, 5 * s),
            (-4 * s, 0, 12 * s, 7 * s),
            (8 * s, 2 * s, 11 * s, 6 * s),
            (18 * s, 5 * s, 8 * s, 4 * s),
        ]
        for ox, oy, rx, ry in puffs:
            fill_ellipse(px, w, h, cx + ox, cy + oy + 2, rx, ry, (196, 200, 214, 185))
        for ox, oy, rx, ry in puffs:
            fill_ellipse(px, w, h, cx + ox, cy + oy, rx * 0.92, ry * 0.85, (246, 244, 248, 215))

    img.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_path)


def generate_hills(out_back, out_front, scale=4):
    w, h = 320, 180

    # Back distant hills
    back = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bpx = back.load()
    for x in range(w):
        ridge = int(122 + math.sin(x * 0.022) * 12 + math.cos(x * 0.055 + 1.2) * 6)
        for y in range(ridge, h):
            bpx[x, y] = (34, 38, 56, 255)
    back.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_back)

    # Front pine forest silhouette
    front = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fpx = front.load()
    rng = random.Random(108)

    for x in range(w):
        ground = int(144 + math.sin(x * 0.03 + 2.0) * 7)
        for y in range(ground, h):
            fpx[x, y] = (16, 18, 26, 255)

    # Pixel pine trees along the foreground ridge
    for tx in range(4, w - 4, 9):
        base_y = int(144 + math.sin(tx * 0.03 + 2.0) * 7)
        tree_h = rng.randint(14, 26)
        for dy in range(tree_h):
            t = dy / max(1, tree_h)
            half_w = int(1 + t * 5.2)
            # Stepped pine branches
            if dy % 4 == 0 and dy > 3:
                half_w = max(1, half_w - 1)
            y = base_y - tree_h + dy
            for dx in range(-half_w, half_w + 1):
                put(fpx, w, h, tx + dx, y, (14, 16, 22, 255))

    front.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(out_front)


def generate_all():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_moon(os.path.join(ASSETS_DIR, "dawn_moon.png"))
    generate_sun(os.path.join(ASSETS_DIR, "dawn_sun.png"))
    generate_stars(os.path.join(ASSETS_DIR, "dawn_stars.png"))
    generate_clouds(os.path.join(ASSETS_DIR, "dawn_clouds.png"))
    generate_hills(
        os.path.join(ASSETS_DIR, "dawn_hills_back.png"),
        os.path.join(ASSETS_DIR, "dawn_hills_front.png"),
    )


if __name__ == "__main__":
    generate_all()
    print("Generated dawn transition sprites in assets/")