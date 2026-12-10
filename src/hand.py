import os
import json
import math
import pygame
from settings import ASSETS_DIR


class PunchHand:
    def __init__(self):
        meta_path = os.path.join(ASSETS_DIR, "cursor_hand_sheet.json")
        with open(meta_path, "r") as f:
            meta = json.load(f)

        sheet_path = os.path.join(ASSETS_DIR, meta["image"])
        sheet = pygame.image.load(sheet_path).convert_alpha()
        self.fw = meta["frame_width"]
        self.fh = meta["frame_height"]

        self.anims = {}
        self.fps = {}
        for name, info in meta["animations"].items():
            row = info["row"]
            self.fps[name] = info["fps"]
            self.anims[name] = [
                sheet.subsurface((i * self.fw, row * self.fh, self.fw, self.fh)).copy()
                for i in range(info["frames"])
            ]

        # Fingertip hotspot for the UI pointing pose (x=10.5, y=5.5 on 36x36 base grid)
        self.point_hotspot = (
            int(round(self.fw * 10.5 / 36.0)),
            int(round(self.fh * 5.5 / 36.0)),
        )

        self.mode = "ui"  # "ui" or "combat"
        self.punching = False
        self.timer = 0.0
        self.base_duration = len(self.anims["punch"]) / float(self.fps["punch"])
        self.duration = self.base_duration

        self.click_timer = 0.0
        self.click_duration = 1.0 / float(self.fps["point"])

        self.clench_frame = 0.0
        self.clench_hold = 0.0
        self.hovering_target = False
        self.impact_radius = 0
        self.flurry_jx = 0
        self.flurry_jy = 0

    def set_mode(self, mode):
        if self.mode == mode:
            return
        self.mode = mode
        if mode == "ui":
            self.punching = False
            self.timer = 0.0
            self.clench_frame = 0.0
            self.clench_hold = 0.0
        else:
            self.click_timer = 0.0

    def click(self):
        self.click_timer = self.click_duration

    def punch(self, rapid_rate=0.0, flurry_jitter=(0, 0)):
        if self.mode == "ui":
            self.click()
            return
        self.punching = True
        self.timer = 0.0
        if rapid_rate > 0.0:
            self.duration = max(0.055, min(self.base_duration, 0.85 / rapid_rate))
        else:
            self.duration = self.base_duration
        self.flurry_jx, self.flurry_jy = flurry_jitter
        self.clench_frame = float(len(self.anims["clench"]) - 1)
        self.clench_hold = 0.14

    def update(self, dt, hovering_target=False, impact_radius=0):
        self.hovering_target = hovering_target
        self.impact_radius = impact_radius
        if self.click_timer > 0.0:
            self.click_timer = max(0.0, self.click_timer - dt)

        if self.mode == "ui":
            return

        if self.punching:
            self.timer += dt
            if self.timer >= self.duration:
                self.punching = False
                self.timer = 0.0
                self.flurry_jx = 0
                self.flurry_jy = 0
            return

        if self.clench_hold > 0.0:
            self.clench_hold = max(0.0, self.clench_hold - dt)

        max_idx = float(len(self.anims["clench"]) - 1)
        rate = float(self.fps["clench"])
        want_clench = hovering_target or self.clench_hold > 0.0 or pygame.mouse.get_pressed()[0]
        if want_clench:
            self.clench_frame = min(max_idx, self.clench_frame + rate * dt)
        else:
            self.clench_frame = max(0.0, self.clench_frame - rate * dt)

    def draw(self, screen, mouse_pos, target_pos=None):
        if self.mode == "ui":
            pressed = self.click_timer > 0.0 or pygame.mouse.get_pressed()[0]
            frame = self.anims["point"][1 if pressed else 0]
            hx, hy = self.point_hotspot
            screen.blit(frame, (mouse_pos[0] - hx, mouse_pos[1] - hy))
            return

        dx = 0.0
        dy = 0.0
        dist = 0.0
        if target_pos is not None:
            dx = target_pos[0] - mouse_pos[0]
            dy = target_pos[1] - mouse_pos[1]
            dist = math.hypot(dx, dy)

        base_angle = -math.degrees(math.atan2(dy, dx)) - 90 if dist > 0 else 0.0

        scale = 1.0
        offset_x = 0
        offset_y = 0

        if self.punching:
            progress = min(1.0, self.timer / self.duration)
            if progress < 0.35:
                t = progress / 0.35
                t = 1 - (1 - t) ** 2
            else:
                t = 1.0 - ((progress - 0.35) / 0.65)

            frame = self.anims["punch"][1 if t >= 0.55 else 0]
            scale = 1.0 - (0.18 * t)
            if dist > 0:
                offset_x = int((dx / dist) * 10 * t)
                offset_y = int((dy / dist) * 10 * t)
        else:
            max_idx = len(self.anims["clench"]) - 1
            idx = max(0, min(max_idx, int(round(self.clench_frame))))
            frame = self.anims["clench"][idx]

        if self.impact_radius > 0:
            ring_r = 22 + self.impact_radius
            ring_surf = pygame.Surface((ring_r * 2 + 6, ring_r * 2 + 6), pygame.SRCALPHA)
            rc = ring_r + 3
            ring_alpha = 95 if (self.hovering_target or self.punching) else 46
            ring_col = (238, 124, 92, ring_alpha) if self.hovering_target else (228, 194, 138, ring_alpha)
            pygame.draw.circle(ring_surf, (24, 12, 12, ring_alpha // 2), (rc, rc), ring_r + 1, 3)
            pygame.draw.circle(ring_surf, ring_col, (rc, rc), ring_r, 2)
            screen.blit(ring_surf, (mouse_pos[0] - rc, mouse_pos[1] - rc))

        surf = frame
        if abs(scale - 1.0) > 1e-3:
            w = max(1, int(self.fw * scale))
            h = max(1, int(self.fh * scale))
            surf = pygame.transform.scale(surf, (w, h))
        surf = pygame.transform.rotate(surf, base_angle)
        rect = surf.get_rect(
            center=(
                mouse_pos[0] + offset_x + self.flurry_jx,
                mouse_pos[1] + offset_y + self.flurry_jy,
            )
        )
        screen.blit(surf, rect)