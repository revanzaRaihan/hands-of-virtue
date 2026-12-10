import os
import json
import math
import random
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR, GOLD_COLOR, PASS_COLOR, TEXT_COLOR
from fonts import get_font
from audio import audio
from settings_menu import draw_settings_badge
from unlock_popup import UnlockHighlightPopup


class GuildMenu:
    def __init__(self):
        self.time = 0.0
        self.mode = "SCROLL_OPENING"  # SCROLL_OPENING, DIALOGUE, SCROLL_CLOSING, BOOK_OPENING, BOOK_OPEN, BOOK_CLOSING
        self.scroll_anim = 0.0
        self.pending_action = None
        self.book_anim = 0.0

        self.bg = pygame.image.load(os.path.join(ASSETS_DIR, "guild_bg.png")).convert_alpha()
        self.mid = pygame.image.load(os.path.join(ASSETS_DIR, "guild_mid.png")).convert_alpha()
        self.fg = pygame.image.load(os.path.join(ASSETS_DIR, "guild_fg.png")).convert_alpha()
        self.scroll_left = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_left.png")).convert_alpha()
        self.scroll_mid = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_mid.png")).convert_alpha()
        self.scroll_right = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_right.png")).convert_alpha()
        self.icon_pouch = pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_pouch.png")).convert_alpha()
        self.icon_day = pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_day.png")).convert_alpha()
        self.icon_back = pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_back.png")).convert_alpha()

        self._load_patrons()
        self._load_lady()
        self._load_tome_anim()
        self._load_torches()

        self.scene_surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.vignette = self._build_vignette()
        self.torch_glow = self._build_torch_glow(200)

        self.mx = 0.0
        self.my = 0.0
        self.cam_x = WIDTH * 0.5
        self.cam_y = HEIGHT * 0.5
        self.cam_zoom = 1.0
        self.target_cam_x = WIDTH * 0.5
        self.target_cam_y = HEIGHT * 0.46
        self.target_cam_zoom = 1.12

        rng = random.Random(99)
        self.motes = [
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "vy": rng.uniform(6, 18),
                "vx": rng.uniform(-6, 6),
                "size": rng.choice([2, 3]),
                "phase": rng.uniform(0, math.tau),
                "warm": rng.random() < 0.7,
            }
            for _ in range(34)
        ]

        self.name_font = get_font(16, bold=True)
        self.dialog_font = get_font(17, bold=True)
        self.opt_font = get_font(16, bold=True)
        self.small_font = get_font(13, bold=True)
        self.hud_font = get_font(16, bold=True)

        self.p_idx = 0
        self.p_timer = 0.0

        self.t_idx = 0
        self.t_timer = 0.0

        self.lady_state = "idle"
        self.l_idx = 0
        self.l_timer = 0.0

        self.full_text = ""
        self.shown_chars = 0.0
        self.type_speed = 42.0
        self._prev_shown_int = 0

        self.selected_opt = 0
        self.opt_rects = []
        self.btn_back = pygame.Rect(20, 18, 134, 40)
        self.back_hovered = False
        self._prev_back_hovered = False
        self.btn_settings = pygame.Rect(164, 18, 40, 40)
        self.settings_hovered = False
        self._prev_settings_hovered = False

        self.chat_lines = [
            "The slimes get denser every morning. Don't skimp on your upgrades.",
            "That old tome has been in the guild for decades. Pick your path carefully.",
            "Some adventurers chase raw power, others chase coin. Both pay the bill.",
            "The boys at the side tables? Mostly bragging about slimes they never smashed.",
            "Take a breather before heading out. The sun won't wait once you step outside.",
        ]
        self.chat_idx = 0
        self.unlock_popup = UnlockHighlightPopup()

    def _build_vignette(self):
        vw, vh = 160, 90
        surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
        cx, cy = vw * 0.5, vh * 0.48
        for y in range(vh):
            for x in range(vw):
                d = math.hypot((x - cx) / (vw * 0.54), (y - cy) / (vh * 0.56))
                if d > 0.48:
                    a = min(195, int(((d - 0.48) / 0.72) ** 1.6 * 195))
                    surf.set_at((x, y), (8, 6, 10, a))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))

    def _build_torch_glow(self, radius):
        sz = 96
        surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c = sz * 0.5
        for y in range(sz):
            for x in range(sz):
                d = math.hypot(x - c, y - c) / c
                if d < 1.0:
                    falloff = (1.0 - d) ** 2.4
                    r = int(255 * falloff)
                    g = int(156 * falloff)
                    b = int(58 * falloff)
                    a = int(112 * falloff)
                    surf.set_at((x, y), (r, g, b, a))
        return pygame.transform.smoothscale(surf, (radius * 2, radius * 2))

    def _load_torches(self):
        with open(os.path.join(ASSETS_DIR, "guild_torch_sheet.json"), "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        self.torch_fps = meta["fps"]
        self.torch_frames = [
            sheet.subsurface((i * fw, 0, fw, fh)).copy()
            for i in range(meta["frames"])
        ]

    def _load_patrons(self):
        with open(os.path.join(ASSETS_DIR, "guild_patrons_sheet.json"), "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        self.patron_w = fw
        self.patrons = {}
        for side, info in meta["groups"].items():
            row = info["row"]
            self.patron_fps = info["fps"]
            self.patrons[side] = [
                sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                for i in range(info["frames"])
            ]

    def _load_lady(self):
        with open(os.path.join(ASSETS_DIR, "lady_sheet.json"), "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        scale = 1.45

        self.lady_anims = {}
        self.lady_fps = {}
        for name, info in meta["animations"].items():
            row = info["row"]
            self.lady_fps[name] = info["fps"]
            self.lady_anims[name] = [
                pygame.transform.scale(
                    sheet.subsurface((i * fw, row * fh, fw, fh)).copy(),
                    (int(fw * scale), int(fh * scale)),
                )
                for i in range(info["frames"])
            ]

    def _load_tome_anim(self):
        with open(os.path.join(ASSETS_DIR, "tome_open_sheet.json"), "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        self.tome_frames = [
            sheet.subsurface((i * fw, 0, fw, fh)).copy()
            for i in range(meta["frames"])
        ]
        self.tome_counter = pygame.transform.scale(self.tome_frames[0], (fw // 2, fh // 2))

    def _set_dialogue(self, text):
        self.full_text = text
        self.shown_chars = 0.0
        self._prev_shown_int = 0
        self.lady_state = "talk"
        self.l_idx = 0
        self.l_timer = 0.0

    def on_enter(self, round_mgr):
        self.mode = "SCROLL_OPENING"
        self.scroll_anim = 0.0
        self.pending_action = None
        self.book_anim = 0.0
        self.selected_opt = 0
        self._prev_back_hovered = False
        self.settings_hovered = False
        self._prev_settings_hovered = False
        self.unlock_popup.close()

        self.cam_x = WIDTH * 0.5
        self.cam_y = HEIGHT * 0.5
        self.cam_zoom = 1.02

        lines = [
            f"Welcome back. Day {round_mgr.round_number}'s bill of {round_mgr.bill}g is paid. What's the plan?",
            f"You made it through Day {round_mgr.round_number}. {round_mgr.bill}g settled—{round_mgr.total_coins}g is yours.",
            f"Rough shift? Your {round_mgr.bill}g tab is cleared. Want to look through the Guild Tome?",
        ]
        self._set_dialogue(random.choice(lines))
        self._scroll_open_sfx_played = False
        audio.set_bgm_duck(1.0)
        audio.play_bgm("guild", fade_sec=0.85)

    def _get_options(self, round_mgr):
        return [
            ("OPEN_BOOK", "Open the Guild Tome  (Upgrades)", (132, 64, 18)),
            ("CHAT", "Talk with Lady", (72, 48, 30)),
            ("NEXT_DAY", f"Head out for Day {round_mgr.round_number + 1}", (34, 108, 46)),
        ]

    def update(self, dt, mouse_pos, skill_tree):
        self.time += dt

        tx = (mouse_pos[0] / WIDTH - 0.5) * 2.0
        ty = (mouse_pos[1] / HEIGHT - 0.5) * 2.0
        self.mx += (tx - self.mx) * min(1.0, dt * 5.0)
        self.my += (ty - self.my) * min(1.0, dt * 5.0)

        for m in self.motes:
            m["y"] -= m["vy"] * dt
            m["x"] += (m["vx"] + math.sin(self.time * 1.4 + m["phase"]) * 6.0) * dt
            if m["y"] < -8:
                m["y"] = HEIGHT + 8
                m["x"] = random.uniform(0, WIDTH)

        self.p_timer += dt
        p_dur = 1.0 / self.patron_fps
        if self.p_timer >= p_dur:
            self.p_timer -= p_dur
            self.p_idx = (self.p_idx + 1) % len(self.patrons["left"])

        self.t_timer += dt
        t_dur = 1.0 / self.torch_fps
        if self.t_timer >= t_dur:
            self.t_timer -= t_dur
            self.t_idx = (self.t_idx + 1) % len(self.torch_frames)

        if self.mode == "DIALOGUE" and self.shown_chars < len(self.full_text):
            self.shown_chars = min(len(self.full_text), self.shown_chars + self.type_speed * dt)
            cur_int = int(self.shown_chars)
            if cur_int > self._prev_shown_int:
                ch = self.full_text[cur_int - 1]
                if ch.isalnum():
                    audio.play_lady_talk(sad=False)
                self._prev_shown_int = cur_int
            self.lady_state = "talk"
        else:
            if self.lady_state != "idle":
                self.lady_state = "idle"
                self.l_idx = 0
                self.l_timer = 0.0

        self.l_timer += dt
        l_dur = 1.0 / self.lady_fps[self.lady_state]
        if self.l_timer >= l_dur:
            self.l_timer -= l_dur
            self.l_idx = (self.l_idx + 1) % len(self.lady_anims[self.lady_state])

        if self.mode == "SCROLL_OPENING":
            if not getattr(self, "_scroll_open_sfx_played", False):
                self._scroll_open_sfx_played = True
                audio.play("scroll_open")
            self.target_cam_x = WIDTH * 0.5
            self.target_cam_y = HEIGHT * 0.47
            self.target_cam_zoom = 1.10
            self.scroll_anim = min(1.0, self.scroll_anim + dt * 2.6)
            if self.scroll_anim >= 1.0:
                self.mode = "DIALOGUE"

        elif self.mode == "DIALOGUE":
            self.target_cam_x = WIDTH * 0.5
            self.target_cam_y = HEIGHT * 0.47
            self.target_cam_zoom = 1.10
            self.settings_hovered = self.btn_settings.collidepoint(mouse_pos)
            if self.settings_hovered and not self._prev_settings_hovered:
                audio.play_hover()
            self._prev_settings_hovered = self.settings_hovered
            for i, rect in enumerate(self.opt_rects):
                if rect.collidepoint(mouse_pos):
                    if self.selected_opt != i:
                        self.selected_opt = i
                        audio.play_hover()
                    break

        elif self.mode == "SCROLL_CLOSING":
            self.scroll_anim = max(0.0, self.scroll_anim - dt * 3.4)
            if self.scroll_anim <= 0.0:
                action = self.pending_action
                self.pending_action = None
                if action == "OPEN_BOOK":
                    self.mode = "BOOK_OPENING"
                    self.book_anim = 0.0
                    audio.play("tome_open")
                    audio.set_bgm_duck(0.68)
                elif action == "NEXT_DAY":
                    audio.set_bgm_duck(1.0)
                    return "NEXT_DAY"
                else:
                    self.mode = "SCROLL_OPENING"
                    self._scroll_open_sfx_played = False

        elif self.mode == "BOOK_OPENING":
            self.book_anim = min(1.0, self.book_anim + dt * 1.35)
            self.target_cam_x = WIDTH * 0.5
            self.target_cam_y = HEIGHT * 0.72
            self.target_cam_zoom = 2.15
            if self.book_anim >= 1.0:
                self.mode = "BOOK_OPEN"

        elif self.mode == "BOOK_OPEN":
            self.target_cam_x = WIDTH * 0.5
            self.target_cam_y = HEIGHT * 0.72
            self.target_cam_zoom = 2.15
            if self.unlock_popup.active:
                self.unlock_popup.update(dt, mouse_pos)
                self.back_hovered = False
                self._prev_back_hovered = False
                self.settings_hovered = False
                self._prev_settings_hovered = False
            else:
                skill_tree.update(dt, mouse_pos)
                self.back_hovered = self.btn_back.collidepoint(mouse_pos)
                if self.back_hovered and not self._prev_back_hovered:
                    audio.play_hover()
                self._prev_back_hovered = self.back_hovered
                self.settings_hovered = self.btn_settings.collidepoint(mouse_pos)
                if self.settings_hovered and not self._prev_settings_hovered:
                    audio.play_hover()
                self._prev_settings_hovered = self.settings_hovered

        elif self.mode == "BOOK_CLOSING":
            self.book_anim = max(0.0, self.book_anim - dt * 1.65)
            self.target_cam_x = WIDTH * 0.5
            self.target_cam_y = HEIGHT * 0.47
            self.target_cam_zoom = 1.10
            if self.book_anim <= 0.0:
                self.mode = "SCROLL_OPENING"
                self.scroll_anim = 0.0
                self._scroll_open_sfx_played = False
                audio.set_bgm_duck(1.0)

        lerp = min(1.0, dt * 6.5)
        self.cam_x += (self.target_cam_x - self.cam_x) * lerp
        self.cam_y += (self.target_cam_y - self.cam_y) * lerp
        self.cam_zoom += (self.target_cam_zoom - self.cam_zoom) * lerp
        return None

    def _trigger_option(self, action_id):
        if action_id == "OPEN_BOOK":
            self.pending_action = "OPEN_BOOK"
            self.mode = "SCROLL_CLOSING"
            audio.play_confirm()
            audio.play("scroll_close")
            return "CLICK"
        elif action_id == "CHAT":
            line = self.chat_lines[self.chat_idx % len(self.chat_lines)]
            self.chat_idx += 1
            self._set_dialogue(line)
            audio.play_click()
            return "CLICK"
        elif action_id == "NEXT_DAY":
            self.pending_action = "NEXT_DAY"
            self.mode = "SCROLL_CLOSING"
            audio.play_confirm()
            audio.play("scroll_close")
            return "CLICK"
        return None

    def handle_event(self, event, round_mgr, skill_tree):
        if self.mode in ("SCROLL_OPENING", "SCROLL_CLOSING", "BOOK_OPENING", "BOOK_CLOSING"):
            return None

        if self.mode == "BOOK_OPEN":
            if self.unlock_popup.active:
                res = self.unlock_popup.handle_event(event)
                return "CLICK" if res == "DISMISSED" else None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.mode = "BOOK_CLOSING"
                    audio.play_back()
                    audio.play("tome_close")
                    return "CLICK"
                elif event.key == pygame.K_SPACE:
                    audio.play_confirm()
                    audio.play("tome_close")
                    audio.set_bgm_duck(1.0)
                    return "NEXT_DAY"
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.btn_back.collidepoint(event.pos):
                    self.mode = "BOOK_CLOSING"
                    audio.play_back()
                    audio.play("tome_close")
                    return "CLICK"
                elif self.btn_settings.collidepoint(event.pos):
                    return "SETTINGS"
                elif skill_tree.handle_click(event.pos, round_mgr):
                    bought_id = skill_tree.pop_last_bought_node()
                    if bought_id == "s_rap1":
                        self.unlock_popup.open("dual_hands")
                    return "BOUGHT"
            return None

        options = self._get_options(round_mgr)
        typing = self.shown_chars < len(self.full_text)

        if event.type == pygame.KEYDOWN:
            if typing:
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.shown_chars = len(self.full_text)
                    self._prev_shown_int = len(self.full_text)
                    audio.play_click()
                return None

            if event.key in (pygame.K_UP, pygame.K_w):
                new_opt = (self.selected_opt - 1) % len(options)
                if new_opt != self.selected_opt:
                    self.selected_opt = new_opt
                    audio.play_hover()
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                new_opt = (self.selected_opt + 1) % len(options)
                if new_opt != self.selected_opt:
                    self.selected_opt = new_opt
                    audio.play_hover()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._trigger_option(options[self.selected_opt][0])

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_settings.collidepoint(event.pos):
                return "SETTINGS"

            if typing:
                self.shown_chars = len(self.full_text)
                self._prev_shown_int = len(self.full_text)
                audio.play_click()
                return None

            for i, rect in enumerate(self.opt_rects):
                if rect.collidepoint(event.pos):
                    self.selected_opt = i
                    return self._trigger_option(options[i][0])
            audio.play_click()

        return None

    def _blit_camera(self, screen):
        zoom = max(1.0, self.cam_zoom)
        crop_w = max(1, int(WIDTH / zoom))
        crop_h = max(1, int(HEIGHT / zoom))

        crop_x = int(self.cam_x - crop_w / 2)
        crop_y = int(self.cam_y - crop_h / 2)
        crop_x = max(0, min(WIDTH - crop_w, crop_x))
        crop_y = max(0, min(HEIGHT - crop_h, crop_y))

        sub = self.scene_surf.subsurface((crop_x, crop_y, crop_w, crop_h))
        scaled = pygame.transform.smoothscale(sub, (WIDTH, HEIGHT))
        screen.blit(scaled, (0, 0))

    def _draw_badge_frame(self, screen, rect, hovered=False, border_col=(168, 134, 86)):
        bg = (64, 44, 34, 235) if hovered else (38, 26, 20, 225)
        rim = GOLD_COLOR if hovered else border_col

        pygame.draw.rect(screen, (14, 10, 10), rect.inflate(4, 4), border_radius=6)
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(surf, bg, (0, 0, rect.w, rect.h), border_radius=5)
        pygame.draw.line(surf, (96, 70, 50, 160), (4, 3), (rect.w - 5, 3), 2)
        screen.blit(surf, rect.topleft)
        pygame.draw.rect(screen, rim, rect, width=2, border_radius=5)

    def _draw_top_hud(self, screen, round_mgr):
        day_surf = self.hud_font.render(f"DAY {round_mgr.round_number}", True, (242, 228, 198))
        left_w = 12 + self.icon_day.get_width() + 10 + day_surf.get_width() + 16
        left_rect = pygame.Rect(20, 18, left_w, 40)
        self._draw_badge_frame(screen, left_rect)
        screen.blit(self.icon_day, (left_rect.x + 12, left_rect.centery - self.icon_day.get_height() // 2))
        screen.blit(day_surf, (left_rect.x + 12 + self.icon_day.get_width() + 10, left_rect.centery - day_surf.get_height() // 2 + 1))

        self.btn_settings = pygame.Rect(left_rect.right + 10, 18, 40, 40)
        draw_settings_badge(screen, self.btn_settings, hovered=self.settings_hovered)

        gold_surf = self.hud_font.render(f"{round_mgr.total_coins}g", True, GOLD_COLOR)
        right_w = max(112, 12 + self.icon_pouch.get_width() + 10 + gold_surf.get_width() + 16)
        right_rect = pygame.Rect(WIDTH - right_w - 20, 18, right_w, 40)
        self._draw_badge_frame(screen, right_rect, border_col=(204, 162, 82))
        screen.blit(self.icon_pouch, (right_rect.x + 10, right_rect.centery - self.icon_pouch.get_height() // 2))
        screen.blit(gold_surf, (right_rect.right - gold_surf.get_width() - 16, right_rect.centery - gold_surf.get_height() // 2 + 1))

    def _draw_close_button(self, screen):
        self._draw_badge_frame(screen, self.btn_back, hovered=self.back_hovered)
        screen.blit(self.icon_back, (self.btn_back.x + 12, self.btn_back.centery - self.icon_back.get_height() // 2))
        lbl = self.hud_font.render("CLOSE", True, GOLD_COLOR if self.back_hovered else (242, 228, 198))
        screen.blit(lbl, (self.btn_back.x + 40, self.btn_back.centery - lbl.get_height() // 2 + 1))
        self.btn_settings = pygame.Rect(self.btn_back.right + 10, 18, 40, 40)
        draw_settings_badge(screen, self.btn_settings, hovered=self.settings_hovered)

    def _draw_scroll_box(self, screen, round_mgr):
        if self.scroll_anim <= 0.01:
            return

        eased = 1.0 - (1.0 - self.scroll_anim) ** 3

        lw = self.scroll_left.get_width()
        rw = self.scroll_right.get_width()
        sh = self.scroll_left.get_height()

        max_inner_w = 700
        inner_w = int(max_inner_w * eased)

        total_w = lw + inner_w + rw
        sx = (WIDTH - total_w) // 2
        sy = HEIGHT - sh - 18

        if inner_w > 0:
            mid_scaled = pygame.transform.scale(self.scroll_mid, (inner_w, sh))
            screen.blit(mid_scaled, (sx + lw, sy))

        screen.blit(self.scroll_left, (sx, sy))
        screen.blit(self.scroll_right, (sx + lw + inner_w, sy))

        if self.scroll_anim < 0.85:
            return

        inner_x = sx + lw + 6
        inner_r = sx + lw + inner_w - 6

        tag = pygame.Rect(inner_x, sy - 10, 78, 24)
        pygame.draw.rect(screen, (36, 18, 12), tag.inflate(4, 4), border_radius=3)
        pygame.draw.rect(screen, (132, 56, 42), tag, border_radius=2)
        pygame.draw.rect(screen, (226, 186, 118), tag, width=2, border_radius=2)
        name_surf = self.name_font.render("LADY", True, (255, 244, 220))
        screen.blit(name_surf, (tag.centerx - name_surf.get_width() // 2, tag.centery - name_surf.get_height() // 2))

        visible = self.full_text[: int(self.shown_chars)]
        text_surf = self.dialog_font.render(visible, True, (46, 28, 18))
        screen.blit(text_surf, (inner_x + 4, sy + 42))

        div_y = sy + 72
        pygame.draw.line(screen, (172, 126, 82), (inner_x + 4, div_y), (inner_r - 4, div_y), 2)

        self.opt_rects.clear()
        if self.shown_chars >= len(self.full_text) and self.mode == "DIALOGUE":
            options = self._get_options(round_mgr)
            for i, (_, label, accent) in enumerate(options):
                oy = div_y + 8 + i * 30
                orect = pygame.Rect(inner_x + 4, oy, (inner_r - inner_x) - 8, 26)
                self.opt_rects.append(orect)

                is_sel = (i == self.selected_opt)
                if is_sel:
                    hi = pygame.Surface((orect.w, orect.h), pygame.SRCALPHA)
                    pygame.draw.rect(hi, (138, 86, 38, 42), (0, 0, orect.w, orect.h), border_radius=3)
                    screen.blit(hi, orect.topleft)
                    pygame.draw.rect(screen, (148, 92, 42), orect, width=1, border_radius=3)

                prefix = "> " if is_sel else "  "
                col = accent if is_sel else (96, 66, 42)
                opt_surf = self.opt_font.render(prefix + label, True, col)
                screen.blit(opt_surf, (orect.x + 8, orect.centery - opt_surf.get_height() // 2))
        elif self.mode == "DIALOGUE":
            skip_surf = self.small_font.render("[ Click / Space ]", True, (124, 86, 52))
            screen.blit(skip_surf, (inner_r - skip_surf.get_width() - 6, sy + sh - 34))

    def _draw_tome_transition(self, screen):
        fade_alpha = int(min(1.0, self.book_anim * 1.25) * 215)
        fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        fade.fill((16, 11, 10, fade_alpha))
        screen.blit(fade, (0, 0))

        if self.book_anim > 0.25:
            local = (self.book_anim - 0.25) / 0.75
            idx = min(len(self.tome_frames) - 1, int(local * len(self.tome_frames)))
            frame = self.tome_frames[idx]
            scale = 0.85 + 0.65 * (1.0 - (1.0 - local) ** 2)
            sw = max(1, int(frame.get_width() * scale))
            sh = max(1, int(frame.get_height() * scale))
            scaled = pygame.transform.scale(frame, (sw, sh))
            screen.blit(scaled, ((WIDTH - sw) // 2, (HEIGHT - sh) // 2))

    def draw(self, screen, round_mgr, skill_tree):
        bx = (WIDTH - self.bg.get_width()) // 2
        by = (HEIGHT - self.bg.get_height()) // 2
        wall_x = int(bx - self.mx * 8)
        wall_y = int(by - self.my * 4)

        self.scene_surf.blit(self.bg, (wall_x, wall_y))
        self.scene_surf.blit(self.mid, (wall_x, wall_y))

        flame_l = self.torch_frames[self.t_idx]
        flame_r = self.torch_frames[(self.t_idx + 3) % len(self.torch_frames)]
        fw, fh = flame_l.get_size()

        t_pos_l = (wall_x + 192 * 2, wall_y + 108 * 2)
        t_pos_r = (wall_x + 488 * 2, wall_y + 108 * 2)

        self.scene_surf.blit(flame_l, (t_pos_l[0] - fw // 2, t_pos_l[1] - fh + 12))
        self.scene_surf.blit(flame_r, (t_pos_r[0] - fw // 2, t_pos_r[1] - fh + 12))

        flicker = 0.84 + math.sin(self.time * 9.5) * 0.11 + math.sin(self.time * 18.0) * 0.05
        gw = int(self.torch_glow.get_width() * flicker)
        gh = int(self.torch_glow.get_height() * flicker)
        glow_scaled = pygame.transform.smoothscale(self.torch_glow, (gw, gh))
        for tx, ty in (t_pos_l, t_pos_r):
            self.scene_surf.blit(glow_scaled, (tx - gw // 2, ty - gh // 2 - 10), special_flags=pygame.BLEND_RGBA_ADD)

        beam = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        moon_a = 18 + int(math.sin(self.time * 1.2) * 4)
        pygame.draw.polygon(
            beam,
            (176, 198, 212, moon_a),
            [(40 - int(self.mx * 10), 170), (195 - int(self.mx * 10), 210), (420 - int(self.mx * 14), 600), (110 - int(self.mx * 14), 600)],
        )
        self.scene_surf.blit(beam, (0, 0))

        px_off = int(-self.mx * 14)
        py_off = int(-self.my * 5)
        self.scene_surf.blit(self.patrons["left"][self.p_idx], (48 + px_off, 292 + py_off))
        self.scene_surf.blit(self.patrons["right"][self.p_idx], (WIDTH - self.patron_w - 48 + px_off, 292 + py_off))

        lady_frame = self.lady_anims[self.lady_state][self.l_idx]
        self.scene_surf.blit(lady_frame, ((WIDTH - lady_frame.get_width()) // 2 + int(-self.mx * 16), 270 + int(-self.my * 6)))

        self.scene_surf.blit(self.fg, (int(bx - self.mx * 26), int(by - self.my * 9)))

        if self.book_anim > 0.01 and self.book_anim < 0.45:
            eased = 1.0 - (1.0 - min(1.0, self.book_anim / 0.35)) ** 3
            tx = (WIDTH - self.tome_counter.get_width()) // 2 + int(-self.mx * 26)
            ty = int(516 - eased * 36)
            self.scene_surf.blit(self.tome_counter, (tx, ty))

        for m in self.motes:
            col = (248, 206, 132) if m["warm"] else (178, 198, 212)
            pygame.draw.rect(self.scene_surf, col, (int(m["x"]), int(m["y"]), m["size"], m["size"]))

        self._blit_camera(screen)
        screen.blit(self.vignette, (0, 0))

        if self.mode != "BOOK_OPEN":
            self._draw_top_hud(screen, round_mgr)

        if self.mode in ("SCROLL_OPENING", "DIALOGUE", "SCROLL_CLOSING"):
            self._draw_scroll_box(screen, round_mgr)
        elif self.mode in ("BOOK_OPENING", "BOOK_CLOSING"):
            self._draw_tome_transition(screen)
        elif self.mode == "BOOK_OPEN":
            skill_tree.draw(screen, round_mgr)
            self._draw_close_button(screen)
            if self.unlock_popup.active:
                self.unlock_popup.draw(screen)