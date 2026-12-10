import os
import json
import math
import random
try:
    import pygame
except ImportError:
    pygame = None
from settings import *
from audio import audio


def compute_slime_stats(level, is_shiny=False):
    """Pure stat calculation for normal and coin-bulging Shiny Slimes."""
    lvl = max(1, int(level))
    base_hp = max(1, int(round(BASE_HP * (HP_SCALE ** (lvl - 1)))))
    base_reward = max(1, int(round(BASE_REWARD * (REWARD_SCALE ** (lvl - 1)))))
    base_speed = STATUE_SPEED * min(1.50, 1.0 + (lvl - 1) * 0.055)
    if is_shiny:
        return (
            max(1, int(round(base_hp * SHINY_HP_MULT))),
            max(1, int(round(base_reward * SHINY_REWARD_MULT))),
            base_speed * SHINY_SPEED_MULT,
        )
    return base_hp, base_reward, base_speed


class Statue:
    _anims = None
    _anims_flipped = None
    _shiny_anims = None
    _shiny_anims_flipped = None
    _anim_meta = None

    def __init__(self, radius=36):
        self.base_radius = radius
        self.radius = radius
        self.is_shiny = False
        self._announced_shiny = False
        self._load_sprites()
        self.reset()

    @classmethod
    def _load_sheet_pair(cls, meta_name, sheet_name):
        meta_path = os.path.join(ASSETS_DIR, meta_name)
        sheet_path = os.path.join(ASSETS_DIR, sheet_name)
        with open(meta_path, "r") as f:
            meta = json.load(f)

        sheet = pygame.image.load(sheet_path).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]

        anims = {}
        flipped = {}
        for name, info in meta["animations"].items():
            row = info["row"]
            frames = []
            flips = []
            for i in range(info["frames"]):
                frame = sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                frames.append(frame)
                flips.append(pygame.transform.flip(frame, True, False))
            anims[name] = frames
            flipped[name] = flips
        return anims, flipped, meta["animations"]

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return
        if pygame is None or not pygame.display.get_init() or pygame.display.get_surface() is None:
            return

        cls._anims, cls._anims_flipped, cls._anim_meta = cls._load_sheet_pair(
            "slime_sheet.json", "slime_sheet.png"
        )

        shiny_meta = os.path.join(ASSETS_DIR, "slime_shiny_sheet.json")
        shiny_img = os.path.join(ASSETS_DIR, "slime_shiny_sheet.png")
        if os.path.exists(shiny_meta) and os.path.exists(shiny_img):
            cls._shiny_anims, cls._shiny_anims_flipped, _ = cls._load_sheet_pair(
                "slime_shiny_sheet.json", "slime_shiny_sheet.png"
            )
        else:
            cls._shiny_anims = cls._anims
            cls._shiny_anims_flipped = cls._anims_flipped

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

    def _apply_variant(self, is_shiny=None):
        if is_shiny is None:
            is_shiny = random.random() < SHINY_SLIME_CHANCE
        self.is_shiny = bool(is_shiny)
        self._announced_shiny = False
        self.max_hp, self.reward, self.move_speed = compute_slime_stats(self.level, self.is_shiny)
        self.hp = self.max_hp
        self.radius = self.base_radius + (4 if self.is_shiny else 0)

    def set_round(self, round_number, spawn_delay=0.0):
        self.level = round_number
        self._apply_variant()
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
        self._apply_variant()
        self.sprint_timer = 0.0
        self.spawn_delay = random.uniform(0.50, 1.00)
        self.spawn_from_forest()
        self._set_state("walk")

    def update(self, dt):
        if self.spawn_delay > 0:
            self.spawn_delay -= dt
            return

        if self.is_shiny and not self._announced_shiny:
            self._announced_shiny = True
            audio.play_shiny_spawn()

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
        if self.is_shiny and self._shiny_anims is not None:
            anim_set = self._shiny_anims if self.facing_right else self._shiny_anims_flipped
        else:
            anim_set = self._anims if self.facing_right else self._anims_flipped
        frames = anim_set[self.state]
        sprite = frames[min(self.frame_index, len(frames) - 1)]
        cx = int(self.x + offset[0])
        cy = int(self.y - 12 + offset[1])
        rect = sprite.get_rect(center=(cx, cy))
        screen.blit(sprite, rect)