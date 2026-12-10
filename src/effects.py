import os
import json
import math
import random
import pygame
from settings import ASSETS_DIR


class FloatingText:
    def __init__(self, text, x, y, color):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.timer = 35

    def update(self):
        self.y -= 1.5
        self.timer -= 1

    def draw(self, screen, font, offset=(0, 0)):
        surface = font.render(self.text, True, self.color)
        screen.blit(surface, (self.x - surface.get_width() // 2 + offset[0], self.y + offset[1]))


class ImpactRing:
    def __init__(self, x, y, max_radius=34, color=(255, 255, 255), duration=0.18, width=3):
        self.x = float(x)
        self.y = float(y)
        self.max_radius = max_radius
        self.color = color
        self.duration = duration
        self.timer = duration
        self.width = width

    def update(self, dt):
        self.timer -= dt

    def is_dead(self):
        return self.timer <= 0

    def draw(self, screen, offset=(0, 0)):
        progress = 1.0 - max(0.0, self.timer / self.duration)
        radius = max(2, int(self.max_radius * progress))
        alpha = int(255 * (1.0 - progress))

        surf = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*self.color, alpha), (radius + 2, radius + 2), radius, self.width)
        screen.blit(surf, (int(self.x - radius - 2 + offset[0]), int(self.y - radius - 2 + offset[1])))


class Particle:
    def __init__(self, x, y, color, speed_range=(80, 220), size_range=(3, 7), life_range=(0.2, 0.45)):
        self.x = float(x)
        self.y = float(y)
        self.color = color
        angle = random.uniform(0, math.tau)
        speed = random.uniform(*speed_range)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.size = random.randint(*size_range)
        self.max_life = random.uniform(*life_range)
        self.life = self.max_life

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.92
        self.vy *= 0.92
        self.life -= dt

    def is_dead(self):
        return self.life <= 0

    def draw(self, screen, offset=(0, 0)):
        ratio = max(0.0, self.life / self.max_life)
        cur_size = max(1, int(self.size * ratio))
        rect = pygame.Rect(
            int(self.x - cur_size // 2 + offset[0]),
            int(self.y - cur_size // 2 + offset[1]),
            cur_size,
            cur_size,
        )
        pygame.draw.rect(screen, self.color, rect)


class ScreenShake:
    def __init__(self):
        self.timer = 0.0
        self.intensity = 0
        self.enabled = True

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.timer = 0.0
            self.intensity = 0

    def trigger(self, intensity, duration):
        if not self.enabled:
            return
        if intensity >= self.intensity or self.timer <= 0:
            self.intensity = intensity
            self.timer = duration

    def update(self, dt):
        if self.timer > 0:
            self.timer -= dt
            if self.timer <= 0:
                self.intensity = 0

    def get_offset(self):
        if not self.enabled or self.timer <= 0 or self.intensity <= 0:
            return (0, 0)
        return (
            random.randint(-self.intensity, self.intensity),
            random.randint(-self.intensity, self.intensity),
        )


class SpriteVFX:
    _anims = None
    _anim_meta = None

    def __init__(self, x, y, variant="hit", scale=1.0):
        self._load_sprites()
        self.x = float(x)
        self.y = float(y)
        self.variant = variant
        self.fps = self._anim_meta[variant]["fps"]
        self.angle = random.choice([0, 90, 180, 270]) if variant != "hit" else random.uniform(0, 360)
        self.scale = scale
        self.frame_index = 0
        self.timer = 0.0
        self.dead = False

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return
        meta_path = os.path.join(ASSETS_DIR, "punch_vfx_sheet.json")
        sheet_path = os.path.join(ASSETS_DIR, "punch_vfx_sheet.png")
        with open(meta_path, "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(sheet_path).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]

        cls._anims = {}
        cls._anim_meta = meta["animations"]
        for name, info in cls._anim_meta.items():
            row = info["row"]
            cls._anims[name] = [
                sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                for i in range(info["frames"])
            ]

    def update(self, dt):
        if self.dead:
            return
        self.timer += dt
        frame_dur = 1.0 / self.fps
        while self.timer >= frame_dur:
            self.timer -= frame_dur
            self.frame_index += 1
            if self.frame_index >= len(self._anims[self.variant]):
                self.dead = True
                break

    def is_dead(self):
        return self.dead

    def draw(self, screen, offset=(0, 0)):
        if self.dead:
            return
        frame = self._anims[self.variant][self.frame_index]
        if self.scale != 1.0:
            w = max(1, int(frame.get_width() * self.scale))
            h = max(1, int(frame.get_height() * self.scale))
            frame = pygame.transform.scale(frame, (w, h))
        if self.angle != 0:
            frame = pygame.transform.rotate(frame, self.angle)
        rect = frame.get_rect(center=(int(self.x + offset[0]), int(self.y + offset[1])))
        screen.blit(frame, rect)