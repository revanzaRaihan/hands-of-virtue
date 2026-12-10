import os
import math
import random
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR
from fonts import get_font
from audio import audio


class StartScreen:
    def __init__(self, save_summary=None):
        self.time = 0.0
        self.state = "ACTIVE"  # ACTIVE, FADING_OUT
        self.pending_action = "START"
        self.fade_alpha = 255.0
        self.fade_in_hold = 0.45
        self.fade_in_dur = 3.6
        self.fade_in_elapsed = 0.0
        self._fade_surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        self._fade_surf.fill((0, 0, 0))

        self.forest_bg = pygame.image.load(os.path.join(ASSETS_DIR, "start_forest_bg.png")).convert_alpha()
        self.boss_head = pygame.image.load(os.path.join(ASSETS_DIR, "boss_joulupukki_head.png")).convert_alpha()
        self.ground = pygame.image.load(os.path.join(ASSETS_DIR, "start_ground.png")).convert_alpha()
        self.hand_l = pygame.image.load(os.path.join(ASSETS_DIR, "start_hand_l.png")).convert_alpha()
        self.hand_r = pygame.image.load(os.path.join(ASSETS_DIR, "start_hand_r.png")).convert_alpha()

        self.vignette = self._build_vignette()

        self.title_font = get_font(54, bold=True)
        self.sub_font = get_font(15, bold=True)
        self.menu_font = get_font(22, bold=True)
        self.tag_font = get_font(13, bold=True)

        # Classic dark RPG menu box (dynamically includes Continue when a save exists)
        self.save_summary = None
        self.options = []
        self.selected = 0
        self.menu_box = pygame.Rect(0, 0, 250, 134)
        self.opt_rects = []
        self.set_save_summary(save_summary)

        self.mx = 0.0
        self.my = 0.0

        rng = random.Random(77)
        self.motes = [
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "vy": rng.uniform(12, 34),
                "vx": rng.uniform(-8, 8),
                "size": rng.choice([2, 3, 4]),
                "phase": rng.uniform(0, math.tau),
                "warm": rng.random() < 0.5,
            }
            for _ in range(38)
        ]

    def _build_vignette(self):
        vw, vh = 160, 90
        surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
        cx, cy = vw * 0.5, vh * 0.48
        for y in range(vh):
            for x in range(vw):
                d = math.hypot((x - cx) / (vw * 0.52), (y - cy) / (vh * 0.55))
                if d > 0.42:
                    a = min(230, int(((d - 0.42) / 0.78) ** 1.65 * 230))
                    surf.set_at((x, y), (8, 6, 10, a))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))

    def update(self, dt, mouse_pos):
        dt_clamped = min(dt, 0.05)
        self.time += dt_clamped

        tx = (mouse_pos[0] / WIDTH - 0.5) * 2.0
        ty = (mouse_pos[1] / HEIGHT - 0.5) * 2.0
        lerp = min(1.0, dt_clamped * 6.0)
        self.mx += (tx - self.mx) * lerp
        self.my += (ty - self.my) * lerp

        for m in self.motes:
            m["y"] -= m["vy"] * dt_clamped
            m["x"] += (m["vx"] + math.sin(self.time * 1.6 + m["phase"]) * 8.0) * dt_clamped
            if m["y"] < -10:
                m["y"] = HEIGHT + 10
                m["x"] = random.uniform(0, WIDTH)

        if self.state == "ACTIVE":
            if self.fade_alpha > 0.0:
                self.fade_in_elapsed += dt_clamped
                if self.fade_in_elapsed <= self.fade_in_hold:
                    self.fade_alpha = 255.0
                else:
                    t = min(1.0, (self.fade_in_elapsed - self.fade_in_hold) / max(0.01, self.fade_in_dur))
                    # Quintic smootherstep for a slow, velvety emergence from pure black
                    eased = t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
                    self.fade_alpha = max(0.0, 255.0 * (1.0 - eased))

            if self.fade_alpha <= 80.0:
                for i, rect in enumerate(self.opt_rects):
                    if rect.collidepoint(mouse_pos):
                        if self.selected != i:
                            self.selected = i
                            audio.play_hover()
                        break

        elif self.state == "FADING_OUT":
            self.fade_alpha = min(255.0, self.fade_alpha + dt_clamped * 320.0)
            if self.fade_alpha >= 255.0:
                return self.pending_action

        return None

    def set_save_summary(self, save_summary):
        self.save_summary = save_summary
        if save_summary is not None:
            self.options = [
                ("CONTINUE", "Continue"),
                ("PLAY", "New Game"),
                ("SETTINGS", "Settings"),
                ("QUIT", "Quit"),
            ]
            box_w = 252
            box_h = 20 + len(self.options) * 38
            box_y = HEIGHT // 2 + 44
        else:
            self.options = [
                ("PLAY", "New Game"),
                ("SETTINGS", "Settings"),
                ("QUIT", "Quit"),
            ]
            box_w = 230
            box_h = 20 + len(self.options) * 38
            box_y = HEIGHT // 2 + 64

        self.menu_box = pygame.Rect(WIDTH // 2 - box_w // 2, box_y, box_w, box_h)
        self.opt_rects = [
            pygame.Rect(self.menu_box.x + 12, self.menu_box.y + 12 + i * 38, self.menu_box.w - 24, 34)
            for i in range(len(self.options))
        ]
        self.selected = 0

    def reset(self, save_summary=None):
        self.state = "ACTIVE"
        self.pending_action = "START"
        self.fade_alpha = 255.0
        self.fade_in_hold = 0.15
        self.fade_in_dur = 1.6
        self.fade_in_elapsed = 0.0
        self.set_save_summary(save_summary)

    def _activate(self, action_id):
        if action_id == "CONTINUE":
            self.state = "FADING_OUT"
            self.pending_action = "CONTINUE"
            audio.play_start_game()
            audio.stop_bgm(fade_sec=0.55)
            return "CLICK"
        elif action_id == "PLAY":
            self.state = "FADING_OUT"
            self.pending_action = "START"
            audio.play_start_game()
            audio.stop_bgm(fade_sec=0.55)
            return "CLICK"
        elif action_id == "SETTINGS":
            return "SETTINGS"
        elif action_id == "QUIT":
            audio.play_back()
            return "QUIT"
        return None

    def handle_event(self, event):
        if self.state != "ACTIVE" or self.fade_alpha > 80.0:
            return None

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                new_sel = (self.selected - 1) % len(self.options)
                if new_sel != self.selected:
                    self.selected = new_sel
                    audio.play_hover()
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                new_sel = (self.selected + 1) % len(self.options)
                if new_sel != self.selected:
                    self.selected = new_sel
                    audio.play_hover()
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                return self._activate(self.options[self.selected][0])
            elif event.key == pygame.K_ESCAPE:
                audio.play_back()
                return "QUIT"

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self.opt_rects):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    return self._activate(self.options[i][0])
            audio.play_click()

        return None

    def _draw_rpg_menu(self, screen):
        box = self.menu_box

        # Semi-transparent dark window backing
        panel = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        panel.fill((12, 10, 14, 212))
        screen.blit(panel, box.topleft)

        # Classic thin metallic grey RPG double-frame
        pygame.draw.rect(screen, (8, 6, 10), box.inflate(4, 4), width=2)
        pygame.draw.rect(screen, (158, 152, 148), box, width=2)
        pygame.draw.rect(screen, (72, 66, 68), box.inflate(-4, -4), width=1)

        for i, (act_id, label) in enumerate(self.options):
            rect = self.opt_rects[i]
            is_sel = (i == self.selected)

            if is_sel:
                pulse = 86 + int(math.sin(self.time * 4.2) * 16)
                hi = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
                hi.fill((118, 106, 112, pulse))
                pygame.draw.rect(hi, (192, 184, 178, 165), (0, 0, rect.w, rect.h), width=1)
                screen.blit(hi, rect.topleft)

            col = (248, 242, 232) if is_sel else (196, 190, 182)
            shad = self.menu_font.render(label, True, (8, 6, 10))
            txt = self.menu_font.render(label, True, col)
            tx = rect.x + 12
            ty = rect.centery - txt.get_height() // 2 + 1
            screen.blit(shad, (tx + 2, ty + 2))
            screen.blit(txt, (tx, ty))

            if act_id == "CONTINUE" and self.save_summary is not None:
                day_num = self.save_summary["round_number"]
                tag_str = f"Day {day_num}"
                tag_col = (244, 212, 118) if is_sel else (188, 164, 106)
                t_shad = self.tag_font.render(tag_str, True, (8, 6, 10))
                t_txt = self.tag_font.render(tag_str, True, tag_col)
                tag_x = rect.right - t_txt.get_width() - 10
                tag_y = rect.centery - t_txt.get_height() // 2 + 1
                screen.blit(t_shad, (tag_x + 1, tag_y + 1))
                screen.blit(t_txt, (tag_x, tag_y))

    def draw(self, screen):
        # 1. Painterly dark forest (no sky)
        screen.blit(self.forest_bg, (int(-self.mx * 4), int(-self.my * 2)))

        # 2. Dim pale & warm light shafts through the trees
        shaft = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pale_a = 18 + int(math.sin(self.time * 1.4) * 5)
        warm_a = 16 + int(math.cos(self.time * 1.1) * 5)
        pygame.draw.polygon(shaft, (206, 218, 214, pale_a), [(260, 0), (470, 0), (620, 620), (360, 620)])
        pygame.draw.polygon(shaft, (246, 194, 118, warm_a), [(790, 0), (980, 0), (880, 620), (650, 620)])
        screen.blit(shaft, (0, 0))

        # 3. Boss: Floating Tilted Head ONLY
        breath = math.sin(self.time * 1.2) * 9.0
        tilt_angle = -9.5 + math.sin(self.time * 0.85) * 2.8
        rot_head = pygame.transform.rotate(self.boss_head, tilt_angle)
        head_cx = WIDTH // 2 + int(-self.mx * 12)
        head_cy = int(285 + breath - self.my * 4)
        head_rect = rot_head.get_rect(center=(head_cx, head_cy))
        screen.blit(rot_head, head_rect)

        # 4. Painterly aftermath grassland + Lady & fallen people silhouettes
        screen.blit(self.ground, (int(-self.mx * 14), 0))

        # 5. Dim pale & warm light motes
        for m in self.motes:
            col = (246, 204, 134) if m["warm"] else (188, 202, 204)
            pygame.draw.rect(screen, col, (int(m["x"]), int(m["y"]), m["size"], m["size"]))

        # 6. Normalized Painterly Floating Player Hands
        fl_bob_l = math.sin(self.time * 2.9) * 7.0
        fl_bob_r = math.sin(self.time * 2.9 + 0.7) * 7.0
        hl_x = WIDTH // 2 - 210 + int(-self.mx * 24)
        hr_x = WIDTH // 2 + 210 - self.hand_r.get_width() + int(-self.mx * 24)
        h_base_y = HEIGHT - self.hand_l.get_height() - 28

        sh_l = pygame.Surface((92, 20), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_l, (8, 8, 10, 145), (0, 0, 92, 20))
        screen.blit(sh_l, (hl_x + 38, HEIGHT - 34))
        screen.blit(sh_l, (hr_x + 38, HEIGHT - 34))

        screen.blit(self.hand_l, (hl_x, int(h_base_y + fl_bob_l)))
        screen.blit(self.hand_r, (hr_x, int(h_base_y + fl_bob_r)))

        # 7. Dim light vignette overlay
        screen.blit(self.vignette, (0, 0))

        # 8. Title: HANDS OF VIRTUE
        title_str = "HANDS OF VIRTUE"
        title = self.title_font.render(title_str, True, (244, 228, 192))
        outline = self.title_font.render(title_str, True, (10, 8, 12))
        tx = WIDTH // 2 - title.get_width() // 2
        ty = 38

        for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (4, 5)):
            screen.blit(outline, (tx + ox, ty + oy))
        screen.blit(title, (tx, ty))

        sub_str = "PAY THE TAB.  BREAK THE OLD GODS."
        sub = self.sub_font.render(sub_str, True, (206, 198, 182))
        sub_shad = self.sub_font.render(sub_str, True, (10, 8, 12))
        sx = WIDTH // 2 - sub.get_width() // 2
        screen.blit(sub_shad, (sx + 2, ty + 64))
        screen.blit(sub, (sx, ty + 62))

        # 9. Classic Dark RPG Menu Box
        self._draw_rpg_menu(screen)

        # 10. Smooth black fade overlay
        if self.fade_alpha > 0.5:
            self._fade_surf.set_alpha(int(round(self.fade_alpha)))
            screen.blit(self._fade_surf, (0, 0))