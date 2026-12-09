import os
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

VARIANTS = {
    "small": [
        (0.35, 0.52, 0.22, 0.22, 0.0),
        (0.55, 0.48, 0.26, 0.24, 1.5),
        (0.70, 0.54, 0.18, 0.18, 3.1),
    ],
    "medium": [
        (0.26, 0.56, 0.22, 0.24, 0.4),
        (0.45, 0.42, 0.28, 0.28, 1.7),
        (0.64, 0.48, 0.26, 0.26, 2.9),
        (0.78, 0.58, 0.20, 0.20, 4.2),
        (0.50, 0.62, 0.30, 0.22, 5.1),
    ],
    "large": [
        (0.20, 0.56, 0.22, 0.24, 0.0),
        (0.36, 0.40, 0.28, 0.30, 1.1),
        (0.54, 0.36, 0.30, 0.32, 2.3),
        (0.72, 0.44, 0.26, 0.28, 3.6),
        (0.84, 0.58, 0.18, 0.20, 4.8),
        (0.42, 0.64, 0.32, 0.24, 5.5),
        (0.66, 0.64, 0.28, 0.22, 0.8),
    ],
}


def generate_cloud_sheet(out_sheet, out_meta, frames=8, scale=4):
    fw, fh = 64, 40
    names = list(VARIANTS.keys())
    sheet = Image.new("RGBA", (fw * frames, fh * len(names)), (0, 0, 0, 0))

    for row, name in enumerate(names):
        blobs = VARIANTS[name]
        for f in range(frames):
            frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            px = frame.load()
            phase = (f / frames) * math.tau

            for y in range(fh):
                ny = y / fh
                for x in range(fw):
                    nx = x / fw
                    density = 0.0
                    for bx, by, rx, ry, b_phase in blobs:
                        mx = bx + math.sin(phase + b_phase) * 0.035
                        my = by + math.cos(phase + b_phase) * 0.025
                        mr = 1.0 + math.sin(phase + b_phase * 1.5) * 0.08
                        dx = (nx - mx) / (rx * mr)
                        dy = (ny - my) / (ry * mr)
                        d2 = dx * dx + dy * dy
                        if d2 < 1.0:
                            density += (1.0 - d2) ** 1.6

                    if density > 0.08:
                        bayer = BAYER_4X4[y % 4][x % 4] / 16.0
                        val = min(1.0, density * 0.72)
                        if val > 0.62:
                            alpha = 78
                        elif val > 0.34 + bayer * 0.22:
                            alpha = 52
                        elif val > 0.12 + bayer * 0.22:
                            alpha = 26
                        else:
                            alpha = 0
                        if alpha > 0:
                            px[x, y] = (10, 22, 34, alpha)

            sheet.paste(frame, (f * fw, row * fh))

    sheet = sheet.resize(
        (fw * frames * scale, fh * len(names) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

    meta = {
        "image": os.path.basename(out_sheet),
        "frame_width": fw * scale,
        "frame_height": fh * scale,
        "variants": {
            "small":  {"row": 0, "frames": frames, "fps": 6},
            "medium": {"row": 1, "frames": frames, "fps": 5},
            "large":  {"row": 2, "frames": frames, "fps": 4},
        },
    }
    with open(out_meta, "w") as fp:
        json.dump(meta, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_cloud_sheet(
        os.path.join(ASSETS_DIR, "cloud_shadows_sheet.png"),
        os.path.join(ASSETS_DIR, "cloud_shadows_sheet.json"),
    )
    print("Generated: cloud_shadows_sheet.png, cloud_shadows_sheet.json")