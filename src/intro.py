import pygame
from settings import WIDTH, HEIGHT, TEXT_COLOR, GOLD_COLOR

class RoundIntro:
    def __init__(self):
        self.steps = ["3", "2", "1", "SMASH IT ALL!"]
        self.step_duration = 0.65
        self.total_duration = self.step_duration * len(self.steps)
        self.big_font = pygame.font.SysFont("consolas", 54, bold=True)
        self.reset()

    def reset(self):
        self.timer = 0.0
        self.active = True

    def update(self, dt):
        if not self.active:
            return True
        self.timer += dt
        if self.timer >= self.total_duration:
            self.timer = self.total_duration
            self.active = False
            return True
        return False

    def get_zoom(self):
        if not self.active:
            return 1.0
        t = min(1.0, self.timer / self.total_duration)
        eased = 1.0 - (1.0 - t) ** 3
        return 1.85 - (0.85 * eased)

    def get_hud_progress(self):
        if not self.active:
            return 1.0
        start = self.total_duration * 0.45
        if self.timer <= start:
            return 0.0
        return min(1.0, (self.timer - start) / (self.total_duration - start))

    def draw(self, screen):
        if not self.active:
            return

        idx = min(len(self.steps) - 1, int(self.timer / self.step_duration))
        local_t = (self.timer % self.step_duration) / self.step_duration
        text = self.steps[idx]
        color = GOLD_COLOR if idx == len(self.steps) - 1 else TEXT_COLOR

        pop = 1.0 + 0.25 * (1.0 - min(1.0, local_t * 3.5))
        alpha = int(255 * (1.0 - max(0.0, (local_t - 0.72) / 0.28)))

        surf = self.big_font.render(text, True, color)
        w = max(1, int(surf.get_width() * pop))
        h = max(1, int(surf.get_height() * pop))
        surf = pygame.transform.smoothscale(surf, (w, h))
        surf.set_alpha(alpha)

        rect = surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        screen.blit(surf, rect)