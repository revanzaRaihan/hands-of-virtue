import os
import json
import math
import random
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR


class Environment:
    def __init__(self):
        self.ground = pygame.image.load(os.path.join(ASSETS_DIR, "grass_field.png")).convert()

        # Load 8-frame animated forest border spritesheet
        with open(os.path.join(ASSETS_DIR, "forest_border_sheet.json"), "r") as f:
            meta = json.load(f)

        forest_sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        cols = meta["cols"]
        self.forest_fps = meta["fps"]
        self.forest_frames = []
        for i in range(meta["frames"]):
            cx = (i % cols) * fw
            cy = (i // cols) * fh
            self.forest_frames.append(forest_sheet.subsurface((cx, cy, fw, fh)).copy())

        self.forest_index = 0
        self.forest_timer = 0.0

        # Grass tufts
        tuft_sheet = pygame.image.load(os.path.join(ASSETS_DIR, "grass_tufts.png")).convert_alpha()
        tw = tuft_sheet.get_width() // 4
        th = tuft_sheet.get_height()
        self.tuft_frames = [tuft_sheet.subsurface((i * tw, 0, tw, th)).copy() for i in range(4)]

        self.px = 0.0
        self.py = 0.0
        self.wind_time = 0.0

        random.seed(77)
        self.tufts = []
        for _ in range(55):
            x = random.randint(60, WIDTH - 60)
            y = random.randint(60, HEIGHT - 60)
            phase = (x * 0.012) + (y * 0.008)
            self.tufts.append((x, y, phase))

    def update(self, dt, mouse_pos):
        self.wind_time += dt * 3.8

        self.forest_timer += dt
        if self.forest_timer >= 1.0 / self.forest_fps:
            self.forest_timer -= 1.0 / self.forest_fps
            self.forest_index = (self.forest_index + 1) % len(self.forest_frames)

        nx = (mouse_pos[0] / WIDTH - 0.5) * 2.0
        ny = (mouse_pos[1] / HEIGHT - 0.5) * 2.0

        lerp = min(1.0, dt * 6.0)
        self.px += (nx - self.px) * lerp
        self.py += (ny - self.py) * lerp

    def draw_ground(self, screen, shake_offset=(0, 0)):
        gx = int((WIDTH - self.ground.get_width()) // 2 - self.px * 12 + shake_offset[0])
        gy = int((HEIGHT - self.ground.get_height()) // 2 - self.py * 12 + shake_offset[1])
        screen.blit(self.ground, (gx, gy))

        for x, y, phase in self.tufts:
            wave = (math.sin(self.wind_time - phase) + 1.0) * 0.5
            frame_idx = min(3, int(wave * 4))
            tx = int(x - self.px * 12 + shake_offset[0])
            ty = int(y - self.py * 12 + shake_offset[1])
            screen.blit(self.tuft_frames[frame_idx], (tx, ty))

    def draw_foreground(self, screen, shake_offset=(0, 0)):
        frame = self.forest_frames[self.forest_index]
        fx = int((WIDTH - frame.get_width()) // 2 - self.px * 28 + shake_offset[0])
        fy = int((HEIGHT - frame.get_height()) // 2 - self.py * 28 + shake_offset[1])
        screen.blit(frame, (fx, fy))