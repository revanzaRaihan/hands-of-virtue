import os
import json
import math
import random
import pygame
from settings import *


class Statue:
    _anims = None
    _anims_flipped = None
    _anim_meta = None

    def __init__(self, radius=36):
        self.radius = radius
        self._load_sprites()
        self.reset()

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return

        meta_path = os.path.join(ASSETS_DIR, "slime_sheet.json")
        sheet_path = os.path.join(ASSETS_DIR, "slime_sheet.png")

        with open(meta_path, "r") as f:
            meta = json.load(f)

        sheet = pygame.image.load(sheet_path).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]

        cls._anims = {}
        cls._anims_flipped = {}
        cls._anim_meta = meta["animations"]

        for name, info in cls._anim_meta.items():
            row = info["row"]
            frames = []
            flipped = []
            for i in range(info["frames"]):
                frame = sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                frames.append(frame)
                flipped.append(pygame.transform.flip(frame, True, False))
            cls._anims[name] = frames
            cls._anims_flipped[name] = flipped

    def _set_state(self, state):
        if self.state != state:
            self.state = state
            self.frame_index = 0
            self.anim_timer = 0.0

    def reset(self):
        self.state = "idle"
        self.frame_index = 0
        self.anim_timer = 0.0
        self.sprint_timer = 0.0
        self.idle_timer = 0.0
        self.spawn_delay = 0.0
        self.entering = False
        self.facing_right = True
        self.set_round(1)

    def set_round(self, round_number, spawn_delay=0.0):
        self.level = round_number
        self.max_hp = max(1, int(round(BASE_HP * (HP_SCALE ** (self.level - 1)))))
        self.hp = self.max_hp
        self.reward = max(1, int(round(BASE_REWARD * (REWARD_SCALE ** (self.level - 1)))))
        self.move_speed = STATUE_SPEED * min(1.50, 1.0 + (self.level - 1) * 0.055)
        self.sprint_timer = 0.0
        self.idle_timer = 0.0
        self.spawn_delay = spawn_delay
        self.spawn_from_forest()
        self._set_state("walk")

    def spawn_from_forest(self):
        edge = random.choice(["top", "bottom", "left", "right"])
        if edge == "top":
            self.x = float(random.randint(140, WIDTH - 140))
            self.y = 15.0
        elif edge == "bottom":
            self.x = float(random.randint(140, WIDTH - 140))
            self.y = float(HEIGHT - 15)
        elif edge == "left":
            self.x = 15.0
            self.y = float(random.randint(140, HEIGHT - 140))
        else:
            self.x = float(WIDTH - 15)
            self.y = float(random.randint(140, HEIGHT - 140))

        target_x = random.randint(WIDTH // 4, (WIDTH * 3) // 4)
        target_y = random.randint(HEIGHT // 4, (HEIGHT * 3) // 4)
        angle = math.atan2(target_y - self.y, target_x - self.x)

        self.vx = math.cos(angle) * self.move_speed
        self.vy = math.sin(angle) * self.move_speed
        self.facing_right = self.vx >= 0
        self.entering = True

    def is_alive(self):
        return self.spawn_delay <= 0 and self.state != "death"

    def is_clicked(self, mouse_pos, bonus_radius=0):
        if not self.is_alive():
            return False
        dx = mouse_pos[0] - self.x
        dy = mouse_pos[1] - self.y
        return math.hypot(dx, dy) <= self.radius + bonus_radius

    def take_damage(self, amount):
        if not self.is_alive():
            return 0

        self.hp -= amount
        if self.hp <= 0:
            self.hp = 0
            self._set_state("death")
            return self.reward

        self._set_state("hit")
        self.sprint_timer = 1.6
        angle = random.uniform(0, math.tau)
        self.vx = math.cos(angle) * self.move_speed
        self.vy = math.sin(angle) * self.move_speed
        self.facing_right = self.vx >= 0
        return 0

    def _respawn(self):
        self.hp = self.max_hp
        self.sprint_timer = 0.0
        self.spawn_delay = random.uniform(0.50, 1.00)
        self.spawn_from_forest()
        self._set_state("walk")

    def update(self, dt):
        if self.spawn_delay > 0:
            self.spawn_delay -= dt
            return

        info = self._anim_meta[self.state]
        self.anim_timer += dt
        frame_dur = 1.0 / info["fps"]

        while self.anim_timer >= frame_dur:
            self.anim_timer -= frame_dur
            self.frame_index += 1
            if self.frame_index >= info["frames"]:
                if info["loop"]:
                    self.frame_index = 0
                else:
                    if self.state == "hit":
                        self._set_state("sprint")
                    elif self.state == "death":
                        self._respawn()
                        return
                    break

        if self.state == "death" or self.state == "hit":
            return

        speed_mult = 1.0
        if self.state == "sprint":
            speed_mult = 2.1
            self.sprint_timer -= dt
            if self.sprint_timer <= 0:
                self._set_state("walk")
        elif self.state == "idle":
            speed_mult = 0.0
            self.idle_timer -= dt
            if self.idle_timer <= 0:
                angle = random.uniform(0, math.tau)
                self.vx = math.cos(angle) * self.move_speed
                self.vy = math.sin(angle) * self.move_speed
                self._set_state("walk")
        elif self.state == "walk" and not self.entering:
            if random.random() < 0.005:
                self.idle_timer = random.uniform(0.6, 1.2)
                self._set_state("idle")

        self.x += self.vx * speed_mult
        self.y += self.vy * speed_mult

        margin_x = self.radius + 55
        margin_y = self.radius + 55

        if self.entering:
            if margin_x <= self.x <= WIDTH - margin_x and margin_y <= self.y <= HEIGHT - margin_y:
                self.entering = False
        else:
            if self.x <= margin_x:
                self.x = float(margin_x)
                self.vx = abs(self.vx)
            elif self.x >= WIDTH - margin_x:
                self.x = float(WIDTH - margin_x)
                self.vx = -abs(self.vx)

            if self.y <= margin_y:
                self.y = float(margin_y)
                self.vy = abs(self.vy)
            elif self.y >= HEIGHT - margin_y:
                self.y = float(HEIGHT - margin_y)
                self.vy = -abs(self.vy)

        if abs(self.vx) > 0.01:
            self.facing_right = self.vx >= 0

    def draw(self, screen, offset=(0, 0)):
        if self.spawn_delay > 0:
            return
        frames = self._anims[self.state] if self.facing_right else self._anims_flipped[self.state]
        sprite = frames[min(self.frame_index, len(frames) - 1)]
        cx = int(self.x + offset[0])
        cy = int(self.y - 12 + offset[1])
        rect = sprite.get_rect(center=(cx, cy))
        screen.blit(sprite, rect)