import os
import json
import math
import random
import pygame
from settings import ASSETS_DIR
from audio import audio


class CoinDrop:
    _anims = None
    _fps = 10

    def __init__(self, x, y, tier, value):
        self._load_sprites()
        self.x = float(x)
        self.y = float(y)
        self.tier = tier
        self.value = value

        angle = random.uniform(0, math.tau)
        speed = random.uniform(70.0, 175.0)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed

        self.z = 8.0
        self.vz = random.uniform(140.0, 230.0)
        self.gravity = 580.0
        self.bounces = 0

        self.state = "DROP"
        self.rest_timer = random.uniform(0.35, 0.75)
        self.fly_speed = 260.0

        self.frame_index = random.randint(0, len(self._anims[tier]) - 1)
        self.anim_timer = 0.0

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return
        meta_path = os.path.join(ASSETS_DIR, "slime_coins_sheet.json")
        sheet_path = os.path.join(ASSETS_DIR, "slime_coins_sheet.png")
        with open(meta_path, "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(sheet_path).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]

        cls._anims = {}
        for tier, info in meta["tiers"].items():
            row = info["row"]
            cls._fps = info["fps"]
            cls._anims[tier] = [
                sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                for i in range(info["frames"])
            ]

    def update(self, dt, target_pos):
        self.anim_timer += dt
        frame_dur = 1.0 / self._fps
        if self.anim_timer >= frame_dur:
            self.anim_timer -= frame_dur
            self.frame_index = (self.frame_index + 1) % len(self._anims[self.tier])

        if self.state == "DROP":
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vx *= 0.94
            self.vy *= 0.94

            self.vz -= self.gravity * dt
            self.z += self.vz * dt
            if self.z <= 0.0:
                self.z = 0.0
                if self.bounces < 2 and abs(self.vz) > 55.0:
                    self.vz = -self.vz * 0.45
                    self.bounces += 1
                    audio.play_coin_bounce()
                else:
                    self.vz = 0.0
                    self.state = "REST"

        elif self.state == "REST":
            self.rest_timer -= dt
            if self.rest_timer <= 0.0:
                self.state = "FLY"

        elif self.state == "FLY":
            tx, ty = target_pos
            dx = tx - self.x
            dy = ty - self.y
            dist = math.hypot(dx, dy)
            self.fly_speed += 1400.0 * dt

            if dist <= self.fly_speed * dt + 14:
                self.state = "COLLECTED"
                return self.value

            self.x += (dx / dist) * self.fly_speed * dt
            self.y += (dy / dist) * self.fly_speed * dt
            self.z = max(0.0, self.z - 40.0 * dt)

        return 0

    def is_collected(self):
        return self.state == "COLLECTED"

    def draw(self, screen, offset=(0, 0)):
        if self.state == "COLLECTED":
            return

        ox, oy = (0, 0) if self.state == "FLY" else offset

        if self.state != "FLY":
            sh_w = max(8, int(18 - self.z * 0.15))
            sh_h = max(4, int(7 - self.z * 0.05))
            sh_surf = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_surf, (22, 68, 34, 115), (0, 0, sh_w, sh_h))
            screen.blit(sh_surf, (int(self.x - sh_w // 2 + ox), int(self.y + 6 + oy)))

        sprite = self._anims[self.tier][self.frame_index]
        rect = sprite.get_rect(center=(int(self.x + ox), int(self.y - self.z + oy)))
        screen.blit(sprite, rect)


def spawn_slime_loot(x, y, total_value):
    drops = []
    remaining = max(1, int(total_value))

    # Cap gold-coin entity count on high-value late-game kills while preserving exact gold total
    if remaining >= 120:
        gold_slots = 8
        gold_val = remaining // gold_slots
        extra = remaining % gold_slots
        for i in range(gold_slots):
            val = gold_val + (1 if i < extra else 0)
            drops.append(CoinDrop(x, y, "gold", val))
        return drops

    while remaining >= 15:
        drops.append(CoinDrop(x, y, "gold", 15))
        remaining -= 15
    while remaining >= 5:
        drops.append(CoinDrop(x, y, "silver", 5))
        remaining -= 5
    while remaining >= 1:
        drops.append(CoinDrop(x, y, "bronze", 1))
        remaining -= 1

    return drops