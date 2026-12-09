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


def generate_sunray_shaft_sheet(out_sheet, out_meta, frames=4, scale=4):
    fw, fh = 96, 140
    sheet = Image.new("RGBA", (fw * frames, fh), (0, 0, 0, 0))

    # Floating dust motes inside the beam
    motes = [
        (0.32, 0.22, 0.0),
        (0.54, 0.45, 1.5),
        (0.41, 0.68, 3.1),
        (0.62, 0.30, 4.4),
        (0.48, 0.82, 2.2),
    ]

    for f in range(frames):
        frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        px = frame.load()
        phase = (f / frames) * math.tau

        for y in range(fh):
            ny = y / fh
            # Beam widens and slants right as it goes down
            center_x = 22.0 + ny * 46.0
            half_w = 13.0 + ny * 14.0
            # Fade out near top and bottom edges
            vert_fade = math.sin(min(1.0, ny * 1.15) * math.pi * 0.85 + 0.15)

            for x in range(fw):
                dx = (x - center_x) / half_w
                if abs(dx) < 1.0:
                    # Shifting internal light streaks
                    streak1 = math.sin((dx * 4.5) + phase) * 0.5 + 0.5
                    streak2 = math.sin((dx * 8.0) - phase + ny * 1.5) * 0.5 + 0.5
                    core = (1.0 - dx * dx) ** 1.4
                    val = core * vert_fade * (0.55 + 0.30 * streak1 + 0.15 * streak2)

                    bayer = BAYER_4X4[y % 4][x % 4] / 16.0
                    if val > 0.65:
                        alpha = 46
                    elif val > 0.40 + bayer * 0.20:
                        alpha = 30
                    elif val > 0.18 + bayer * 0.22:
                        alpha = 16
                    else:
                        alpha = 0

                    if alpha > 0:
                        px[x, y] = (255, 244, 186, alpha)

        # Animated sunlit dust motes
        for mx_n, my_n, m_phase in motes:
            ny = (my_n + (f / frames) * 0.12) % 0.92
            center_x = 22.0 + ny * 46.0
            half_w = 11.0 + ny * 12.0
            mx = int(center_x + (mx_n - 0.5) * 2.0 * half_w + math.sin(phase + m_phase) * 2.0)
            my = int(ny * fh)
            if 0 <= mx < fw and 0 <= my < fh:
                px[mx, my] = (255, 252, 220, 120)

        sheet.paste(frame, (f * fw, 0))

    sheet = sheet.resize((fw * frames * scale, fh * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "frames": frames,
            "fps": 3,
        }, fp, indent=2)


def generate_sunray_pool_sheet(out_sheet, out_meta, frames=4, scale=4):
    fw, fh = 64, 36
    sheet = Image.new("RGBA", (fw * frames, fh), (0, 0, 0, 0))

    for f in range(frames):
        frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        px = frame.load()
        phase = (f / frames) * math.tau
        cx, cy = fw / 2.0, fh / 2.0

        for y in range(fh):
            for x in range(fw):
                dx = (x - cx) / (fw * 0.44)
                dy = (y - cy) / (fh * 0.42)
                d2 = dx * dx + dy * dy
                if d2 < 1.0:
                    shimmer = math.sin(dx * 5.0 + dy * 3.0 + phase) * 0.16
                    val = ((1.0 - d2) ** 1.3) + shimmer
                    bayer = BAYER_4X4[y % 4][x % 4] / 16.0

                    if val > 0.68:
                        alpha = 52
                    elif val > 0.40 + bayer * 0.22:
                        alpha = 34
                    elif val > 0.16 + bayer * 0.22:
                        alpha = 18
                    else:
                        alpha = 0

                    if alpha > 0:
                        px[x, y] = (255, 246, 175, alpha)

        sheet.paste(frame, (f * fw, 0))

    sheet = sheet.resize((fw * frames * scale, fh * scale), Image.Resampling.NEAREST)
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "frames": frames,
            "fps": 3,
        }, fp, indent=2)


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_sunray_shaft_sheet(
        os.path.join(ASSETS_DIR, "sunray_shaft_sheet.png"),
        os.path.join(ASSETS_DIR, "sunray_shaft_sheet.json"),
    )
    generate_sunray_pool_sheet(
        os.path.join(ASSETS_DIR, "sunray_pool_sheet.png"),
        os.path.join(ASSETS_DIR, "sunray_pool_sheet.json"),
    )
    print("Generated: sunray_shaft_sheet.png, sunray_pool_sheet.png (4 frames each)")