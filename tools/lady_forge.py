import os
import sys
import json
import math
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

# Palette matched to reference
OUTLINE     = (28, 20, 18, 255)
SKIN_LIGHT  = (246, 218, 194, 255)
SKIN_MID    = (228, 190, 162, 255)
SKIN_DARK   = (194, 150, 124, 255)
BLUSH       = (224, 152, 138, 255)

HAIR_DARK   = (72, 46, 32, 255)
HAIR_MID    = (108, 72, 48, 255)
HAIR_LIGHT  = (146, 104, 72, 255)

BONNET_HI   = (246, 240, 224, 255)
BONNET_MID  = (222, 212, 190, 255)
BONNET_SHAD = (178, 166, 142, 255)

HAT_HI      = (228, 204, 138, 255)
HAT_MID     = (196, 168, 102, 255)
HAT_DARK    = (146, 120, 68, 255)

VEST_HI     = (216, 106, 78, 255)
VEST_MID    = (184, 76, 54, 255)
VEST_DARK   = (132, 48, 36, 255)

SKIRT_HI    = (176, 64, 38, 255)
SKIRT_MID   = (138, 44, 24, 255)
SKIRT_DARK  = (92, 28, 16, 255)

APRON_HI    = (244, 236, 216, 255)
APRON_MID   = (216, 204, 178, 255)
APRON_SHAD  = (172, 158, 132, 255)

BASKET_HI   = (208, 168, 108, 255)
BASKET_MID  = (168, 126, 74, 255)
BASKET_DARK = (118, 84, 46, 255)
BOTTLE_COL  = (42, 68, 52, 255)
BOTTLE_HI   = (92, 138, 106, 255)


def put(px, w, h, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h:
        px[ix, iy] = col


def fill_ellipse(px, w, h, cx, cy, rx, ry, col):
    for y in range(int(cy - ry - 1), int(cy + ry + 2)):
        for x in range(int(cx - rx - 1), int(cx + rx + 2)):
            if rx > 0 and ry > 0:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    put(px, w, h, x, y, col)


def fill_rect(px, w, h, x0, y0, x1, y1, col):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            put(px, w, h, x, y, col)


def add_outline(img):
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
                        dst[x, y] = OUTLINE
                        break
    return out


def draw_lady_frame(anim, f, total):
    w, h = 48, 64
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    phase = (f / total) * math.tau
    bob = 1 if (anim == "idle" and f in (2, 3, 4)) else 0
    if anim == "talk" and f in (1, 3):
        bob = -1

    cx = 24
    head_y = 14 + bob
    torso_y = 24 + bob
    hip_y = 37 + bob

    # 1. Straw hat slung behind her head/shoulders
    fill_ellipse(px, w, h, cx + 6, head_y + 4, 8.5, 6.5, HAT_DARK)
    fill_ellipse(px, w, h, cx + 5.5, head_y + 3.5, 7.5, 5.5, HAT_MID)
    fill_ellipse(px, w, h, cx + 4.5, head_y + 2.5, 5.0, 3.5, HAT_HI)

    # 2. Ground shadow
    fill_ellipse(px, w, h, cx, 60, 12, 3, (18, 14, 16, 110))

    # 3. Bare feet / ankles
    fill_rect(px, w, h, cx - 5, 53, cx - 2, 59, SKIN_DARK)
    fill_rect(px, w, h, cx - 5, 53, cx - 3, 58, SKIN_MID)
    fill_rect(px, w, h, cx + 2, 53, cx + 5, 59, SKIN_DARK)
    fill_rect(px, w, h, cx + 2, 53, cx + 4, 58, SKIN_MID)
    # Toes
    fill_rect(px, w, h, cx - 6, 58, cx - 2, 59, SKIN_LIGHT)
    fill_rect(px, w, h, cx + 1, 58, cx + 5, 59, SKIN_LIGHT)

    # 4. Deep rust-red gathered outer skirt (back/sides)
    sway = 1 if (f in (1, 2) and anim == "idle") else 0
    for y in range(hip_y, 53):
        t = (y - hip_y) / 16.0
        half_w = 7.5 + t * 5.5
        for x in range(int(cx - half_w + sway), int(cx + half_w + sway) + 1):
            rel = (x - (cx + sway)) / half_w
            if rel > 0.35:
                col = SKIRT_DARK
            elif rel < -0.25:
                col = SKIRT_HI
            else:
                col = SKIRT_MID
            put(px, w, h, x, y, col)

    # 5. Cream pleated front apron
    for y in range(hip_y + 1, 55):
        t = (y - hip_y) / 18.0
        half_w = 5.0 + t * 3.8
        for x in range(int(cx - half_w - 1 + sway), int(cx + half_w - 1 + sway) + 1):
            pleat = (x + int(t * 2)) % 3
            if pleat == 0:
                col = APRON_SHAD
            elif x < cx - 1:
                col = APRON_HI
            else:
                col = APRON_MID
            put(px, w, h, x, y, col)

    # 6. Woven basket on her left side (viewer's left)
    bx, by = cx - 9, hip_y + 2 + (1 if bob > 0 else 0)
    # Dark bottle peeking out of basket
    fill_rect(px, w, h, bx - 2, by - 6, bx, by - 1, BOTTLE_COL)
    put(px, w, h, bx - 2, by - 5, BOTTLE_HI)
    # Basket body
    fill_ellipse(px, w, h, bx, by + 2, 5.2, 4.2, BASKET_DARK)
    fill_ellipse(px, w, h, bx - 0.5, by + 1.5, 4.5, 3.5, BASKET_MID)
    for gx in range(int(bx - 3), int(bx + 4), 2):
        put(px, w, h, gx, by + 1, BASKET_HI)
        put(px, w, h, gx + 1, by + 3, BASKET_DARK)
    # Cloth draped on basket rim
    fill_rect(px, w, h, bx - 4, by - 1, bx + 3, by, APRON_HI)

    # 7. Torso: Cream blouse + Terracotta vest/bodice
    fill_rect(px, w, h, cx - 6, torso_y, cx + 6, hip_y, APRON_MID)
    fill_rect(px, w, h, cx - 5, torso_y, cx + 4, hip_y, APRON_HI)

    # Terracotta vest
    for y in range(torso_y + 1, hip_y + 1):
        t = (y - torso_y) / 13.0
        hw = int(5 - t * 1.2)
        for x in range(cx - hw, cx + hw + 1):
            if x == cx + hw:
                col = VEST_DARK
            elif x <= cx - 1:
                col = VEST_HI
            else:
                col = VEST_MID
            put(px, w, h, x, y, col)
    # Blouse V-neck opening
    fill_rect(px, w, h, cx - 2, torso_y + 1, cx + 1, torso_y + 4, APRON_HI)
    put(px, w, h, cx - 1, torso_y + 5, APRON_MID)

    # 8. Puffy white sleeves & arms
    # Left arm (resting on basket)
    fill_ellipse(px, w, h, cx - 6.5, torso_y + 4, 3.4, 4.5, APRON_MID)
    fill_ellipse(px, w, h, cx - 7.0, torso_y + 3.5, 2.5, 3.6, APRON_HI)
    fill_ellipse(px, w, h, cx - 7, hip_y - 1, 2.0, 2.0, SKIN_MID)

    # Right arm (gestures gently when talking)
    arm_lift = -2 if (anim == "talk" and f in (1, 2)) else 0
    fill_ellipse(px, w, h, cx + 6.5, torso_y + 4 + arm_lift // 2, 3.4, 4.5, APRON_SHAD)
    fill_ellipse(px, w, h, cx + 6.0, torso_y + 3.5 + arm_lift // 2, 2.6, 3.6, APRON_HI)
    fill_ellipse(px, w, h, cx + 5.5, torso_y + 10 + arm_lift, 2.0, 2.0, SKIN_LIGHT)

    # 9. Neck & Head (3/4 view facing slightly left)
    fill_rect(px, w, h, cx - 2, torso_y - 3, cx + 1, torso_y, SKIN_DARK)
    fill_ellipse(px, w, h, cx - 0.5, head_y, 5.8, 6.2, SKIN_MID)
    fill_ellipse(px, w, h, cx - 1.2, head_y - 0.5, 4.8, 5.2, SKIN_LIGHT)

    # Brown hair framing face
    fill_ellipse(px, w, h, cx + 3.5, head_y - 1, 2.8, 4.8, HAIR_DARK)
    fill_ellipse(px, w, h, cx + 2.5, head_y - 1.5, 2.2, 3.8, HAIR_MID)
    fill_rect(px, w, h, cx - 5, head_y - 5, cx + 2, head_y - 3, HAIR_MID)
    put(px, w, h, cx - 4, head_y - 2, HAIR_DARK)
    put(px, w, h, cx + 2, head_y + 2, HAIR_LIGHT)

    # 10. Cream Bonnet
    fill_ellipse(px, w, h, cx + 1.2, head_y - 4.2, 6.8, 5.2, BONNET_SHAD)
    fill_ellipse(px, w, h, cx + 0.5, head_y - 4.8, 6.2, 4.6, BONNET_MID)
    fill_ellipse(px, w, h, cx - 0.8, head_y - 5.5, 4.8, 3.4, BONNET_HI)
    # Bonnet brim framing forehead
    for dy in range(-5, 3):
        put(px, w, h, cx - 4 + (1 if dy > 0 else 0), head_y + dy, BONNET_HI)

    # 11. Face details (eyes, blush, mouth)
    blink = (anim == "idle" and f == 4)
    if blink:
        fill_rect(px, w, h, cx - 4, head_y + 1, cx - 3, head_y + 1, OUTLINE)
        fill_rect(px, w, h, cx, head_y + 1, cx + 1, head_y + 1, OUTLINE)
    else:
        # Eyes
        put(px, w, h, cx - 4, head_y, OUTLINE)
        put(px, w, h, cx - 4, head_y + 1, OUTLINE)
        put(px, w, h, cx, head_y, OUTLINE)
        put(px, w, h, cx, head_y + 1, OUTLINE)
        # Eye shine
        put(px, w, h, cx - 4, head_y, (255, 255, 255, 220))
        put(px, w, h, cx, head_y, (255, 255, 255, 220))

    # Rosy cheeks
    put(px, w, h, cx - 5, head_y + 2, BLUSH)
    put(px, w, h, cx + 1, head_y + 2, BLUSH)

    # Mouth
    if anim == "talk" and f in (1, 3):
        fill_rect(px, w, h, cx - 3, head_y + 3, cx - 2, head_y + 4, (148, 68, 64, 255))
    else:
        put(px, w, h, cx - 3, head_y + 3, SKIN_DARK)
        put(px, w, h, cx - 2, head_y + 3, SKIN_DARK)

    return add_outline(img)


def generate_lady_sheet(out_sheet, out_meta, scale=4):
    anims = [
        ("idle", 6, 5),
        ("talk", 4, 8),
    ]
    fw, fh = 48, 64
    max_frames = max(cnt for _, cnt, _ in anims)

    sheet = Image.new("RGBA", (fw * max_frames, fh * len(anims)), (0, 0, 0, 0))
    meta_anims = {}

    for row, (name, count, fps) in enumerate(anims):
        for f in range(count):
            frame = draw_lady_frame(name, f, count)
            sheet.paste(frame, (f * fw, row * fh))
        meta_anims[name] = {"row": row, "frames": count, "fps": fps}

    sheet = sheet.resize(
        (fw * max_frames * scale, fh * len(anims) * scale),
        Image.Resampling.NEAREST,
    )
    sheet.save(out_sheet)

    with open(out_meta, "w") as fp:
        json.dump({
            "image": os.path.basename(out_sheet),
            "frame_width": fw * scale,
            "frame_height": fh * scale,
            "animations": meta_anims,
        }, fp, indent=2)


def preview_sheet(sheet_path, meta_path):
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((420, 360))
    pygame.display.set_caption("Lady Sprite Preview [SPACE: toggle idle/talk]")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 16, bold=True)

    with open(meta_path, "r") as f:
        meta = json.load(f)
    sheet = pygame.image.load(sheet_path).convert_alpha()
    fw, fh = meta["frame_width"], meta["frame_height"]

    anims = {}
    for name, info in meta["animations"].items():
        row = info["row"]
        anims[name] = {
            "fps": info["fps"],
            "frames": [sheet.subsurface((i * fw, row * fh, fw, fh)).copy() for i in range(info["frames"])],
        }

    state = "idle"
    idx = 0
    timer = 0.0

    while True:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                state = "talk" if state == "idle" else "idle"
                idx = 0
                timer = 0.0

        timer += dt
        dur = 1.0 / anims[state]["fps"]
        if timer >= dur:
            timer -= dur
            idx = (idx + 1) % len(anims[state]["frames"])

        screen.fill((38, 30, 26))
        frame = anims[state]["frames"][idx]
        screen.blit(frame, ((420 - fw) // 2, (360 - fh) // 2 - 10))
        lbl = font.render(f"STATE: {state.upper()}  [SPACE to toggle]", True, (240, 225, 195))
        screen.blit(lbl, (20, 326))
        pygame.display.flip()


if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    sheet_path = os.path.join(ASSETS_DIR, "lady_sheet.png")
    meta_path = os.path.join(ASSETS_DIR, "lady_sheet.json")
    generate_lady_sheet(sheet_path, meta_path)
    print("Generated: lady_sheet.png, lady_sheet.json")
    if "--preview" in sys.argv:
        preview_sheet(sheet_path, meta_path)