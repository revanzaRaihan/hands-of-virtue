import os
import math
import pygame
from settings import ASSETS_DIR

class PunchHand:
    def __init__(self):
        self.punching = False
        self.timer = 0.0
        self.duration = 0.12
        self.fist_surf = pygame.image.load(os.path.join(ASSETS_DIR, "hand_sprite.png")).convert_alpha()
        self.base_size = self.fist_surf.get_width()

    def punch(self):
        self.punching = True
        self.timer = 0.0

    def update(self, dt):
        if not self.punching:
            return
        self.timer += dt
        if self.timer >= self.duration:
            self.punching = False
            self.timer = 0.0

    def draw(self, screen, mouse_pos, target_pos):
        dx = target_pos[0] - mouse_pos[0]
        dy = target_pos[1] - mouse_pos[1]
        dist = math.hypot(dx, dy)

        base_angle = -math.degrees(math.atan2(dy, dx)) - 90 if dist > 0 else 0.0

        scale = 1.0
        offset_x = 0
        offset_y = 0

        if self.punching:
            progress = self.timer / self.duration
            if progress < 0.35:
                t = progress / 0.35
                t = 1 - (1 - t) ** 2
            else:
                t = 1.0 - ((progress - 0.35) / 0.65)

            scale = 1.0 - (0.22 * t)
            if dist > 0:
                offset_x = int((dx / dist) * 10 * t)
                offset_y = int((dy / dist) * 10 * t)

        size = max(1, int(self.base_size * scale))
        surf = pygame.transform.scale(self.fist_surf, (size, size))
        surf = pygame.transform.rotate(surf, base_angle)
        rect = surf.get_rect(center=(mouse_pos[0] + offset_x, mouse_pos[1] + offset_y))
        screen.blit(surf, rect)