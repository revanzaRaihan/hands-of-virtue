import os
import json
import math
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR, GOLD_COLOR, FAIL_COLOR, TEXT_COLOR
from fonts import get_font
from audio import audio


class GameOverCutscene:
    def __init__(self):
        self.time = 0.0
        self.state = "WALK_IN"  # WALK_IN, SCROLL_OPEN, DIALOGUE, SCROLL_CLOSE, FADE_TO_ALLEY, ALLEY_FADE_IN, ALLEY_LOOP, FADE_TO_HOME
        self.state_timer = 0.0

        self.bg = pygame.image.load(os.path.join(ASSETS_DIR, "guild_bg.png")).convert_alpha()
        self.fg = pygame.image.load(os.path.join(ASSETS_DIR, "guild_fg.png")).convert_alpha()
        self.scroll_left = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_left.png")).convert_alpha()
        self.scroll_mid = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_mid.png")).convert_alpha()
        self.scroll_right = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_right.png")).convert_alpha()

        self._load_patrons()
        self._load_lady()
        self._load_alley()

        self.scene_surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.glow_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        self.name_font = get_font(16, bold=True)
        self.dialog_font = get_font(17, bold=True)
        self.small_font = get_font(13, bold=True)
        self.title_font = get_font(42, bold=True)
        self.sub_font = get_font(16, bold=True)

        self.p_idx = 0
        self.p_timer = 0.0

        self.lady_state = "idle"
        self.l_idx = 0
        self.l_timer = 0.0
        self.lady_x = WIDTH * 0.82

        self.alley_idx = 0
        self.alley_timer = 0.0

        self.cam_x = WIDTH * 0.54
        self.cam_y = HEIGHT * 0.46
        self.cam_zoom = 1.18

        self.scroll_anim = 0.0
        self.fade_alpha = 0.0

        self.lines = []
        self.line_idx = 0
        self.shown_chars = 0.0
        self.type_speed = 38.0
        self._prev_shown_int = 0
        self._step_timer = 0.0

        self.btn_restart = pygame.Rect(WIDTH // 2 - 110, HEIGHT - 76, 220, 42)
        self.restart_hovered = False
        self._prev_restart_hovered = False

    def _set_lady_state(self, state):
        if self.lady_state != state:
            self.lady_state = state
            self.l_idx = 0
            self.l_timer = 0.0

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

    def _load_alley(self):
        with open(os.path.join(ASSETS_DIR, "gameover_alley_sheet.json"), "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]
        cols = meta["cols"]
        self.alley_fps = meta["fps"]
        self.alley_frames = [
            sheet.subsurface(((i % cols) * fw, (i // cols) * fh, fw, fh)).copy()
            for i in range(meta["frames"])
        ]

    def on_enter(self, round_mgr):
        self.time = 0.0
        self.state = "WALK_IN"
        self.state_timer = 0.0
        self.scroll_anim = 0.0
        self.fade_alpha = 0.0

        self.lady_x = WIDTH * 0.80
        self.lady_state = "idle"
        self.l_idx = 0
        self.l_timer = 0.0

        self.cam_x = WIDTH * 0.56
        self.cam_y = HEIGHT * 0.46
        self.cam_zoom = 1.18

        shortfall = max(1, round_mgr.bill - round_mgr.total_coins)
        self.lines = [
            f"Ah... you're back. Let's check the ledger for Day {round_mgr.round_number}.",
            f"Today's bill was {round_mgr.bill}g, and your pouch only holds {round_mgr.total_coins}g. You're {shortfall}g short.",
            "I'm really sorry, but the Guildmaster's rules are strict—unpaid tabs mean losing your room.",
            "Please take your things and head out the back door. Come back when you're ready to start fresh.",
        ]
        self.line_idx = 0
        self.shown_chars = 0.0
        self._prev_shown_int = 0
        self._step_timer = 0.0
        self._prev_restart_hovered = False
        audio.stop_bgm(fade_sec=0.40)

    def update(self, dt, mouse_pos):
        self.time += dt
        self.state_timer += dt

        self.p_timer += dt
        p_dur = 1.0 / self.patron_fps
        if self.p_timer >= p_dur:
            self.p_timer -= p_dur
            self.p_idx = (self.p_idx + 1) % len(self.patrons["left"])

        self.l_timer += dt
        l_dur = 1.0 / self.lady_fps[self.lady_state]
        if self.l_timer >= l_dur:
            self.l_timer -= l_dur
            self.l_idx = (self.l_idx + 1) % len(self.lady_anims[self.lady_state])

        if self.state == "WALK_IN":
            walk_dur = 1.45
            t = min(1.0, self.state_timer / walk_dur)
            eased = 1.0 - (1.0 - t) ** 3
            self.lady_x = WIDTH * 0.80 + (WIDTH * 0.50 - WIDTH * 0.80) * eased
            self.cam_x = WIDTH * 0.56 + (WIDTH * 0.50 - WIDTH * 0.56) * eased
            self.cam_y = HEIGHT * 0.46 + (HEIGHT * 0.42 - HEIGHT * 0.46) * eased
            self.cam_zoom = 1.18 + (1.42 - 1.18) * eased
            self._step_timer += dt
            if self._step_timer >= 0.34 and t < 0.92:
                self._step_timer -= 0.34
                audio.play("footstep")
            if t >= 1.0:
                self.state = "SCROLL_OPEN"
                self.state_timer = 0.0
                audio.play("scroll_open")

        elif self.state == "SCROLL_OPEN":
            self.scroll_anim = min(1.0, self.scroll_anim + dt * 2.6)
            if self.scroll_anim >= 1.0:
                self.state = "DIALOGUE"
                self.state_timer = 0.0
                self.shown_chars = 0.0
                self._prev_shown_int = 0
                self._set_lady_state("talk")

        elif self.state == "DIALOGUE":
            cur_line = self.lines[self.line_idx]
            if self.shown_chars < len(cur_line):
                self.shown_chars = min(len(cur_line), self.shown_chars + self.type_speed * dt)
                cur_int = int(self.shown_chars)
                if cur_int > self._prev_shown_int:
                    ch = cur_line[cur_int - 1]
                    if ch.isalnum():
                        audio.play_lady_talk(sad=True)
                    self._prev_shown_int = cur_int
                self._set_lady_state("talk")
            else:
                self._set_lady_state("idle")

        elif self.state == "SCROLL_CLOSE":
            self._set_lady_state("idle")
            self.scroll_anim = max(0.0, self.scroll_anim - dt * 3.2)
            if self.scroll_anim <= 0.0:
                self.state = "FADE_TO_ALLEY"
                self.state_timer = 0.0

        elif self.state == "FADE_TO_ALLEY":
            self.fade_alpha = min(255.0, self.fade_alpha + dt * 240.0)
            if self.fade_alpha >= 255.0:
                self.state = "ALLEY_FADE_IN"
                self.state_timer = 0.0
                self.alley_idx = 0
                self.alley_timer = 0.0
                audio.play("door_close")
                audio.play_bgm("gameover", fade_sec=0.90)

        elif self.state in ("ALLEY_FADE_IN", "ALLEY_LOOP", "FADE_TO_HOME"):
            self.alley_timer += dt
            a_dur = 1.0 / self.alley_fps
            if self.alley_timer >= a_dur:
                self.alley_timer -= a_dur
                self.alley_idx = (self.alley_idx + 1) % len(self.alley_frames)

            if self.state == "ALLEY_FADE_IN":
                self.fade_alpha = max(0.0, self.fade_alpha - dt * 180.0)
                if self.fade_alpha <= 0.0:
                    self.state = "ALLEY_LOOP"
                    self.state_timer = 0.0
            elif self.state == "ALLEY_LOOP":
                self.restart_hovered = self.btn_restart.collidepoint(mouse_pos)
                if self.restart_hovered and not self._prev_restart_hovered:
                    audio.play_hover()
                self._prev_restart_hovered = self.restart_hovered
            elif self.state == "FADE_TO_HOME":
                self.fade_alpha = min(255.0, self.fade_alpha + dt * 420.0)
                if self.fade_alpha >= 255.0:
                    return "HOME"

        return None

    def handle_event(self, event):
        if self.state == "DIALOGUE":
            advance = (
                (event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN))
                or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1)
            )
            if advance:
                cur_line = self.lines[self.line_idx]
                if self.shown_chars < len(cur_line):
                    self.shown_chars = len(cur_line)
                    self._prev_shown_int = len(cur_line)
                    self._set_lady_state("idle")
                    audio.play_click()
                else:
                    self.line_idx += 1
                    if self.line_idx >= len(self.lines):
                        self.state = "SCROLL_CLOSE"
                        self.state_timer = 0.0
                        self._set_lady_state("idle")
                        audio.play("scroll_close")
                    else:
                        self.shown_chars = 0.0
                        self._prev_shown_int = 0
                        self._set_lady_state("talk")
                        audio.play_click()
                return "CLICK"

        elif self.state == "ALLEY_LOOP":
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self.state = "FADE_TO_HOME"
                self.state_timer = 0.0
                audio.play_confirm()
                audio.stop_bgm(fade_sec=0.45)
                return "CLICK"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.btn_restart.collidepoint(event.pos):
                    self.state = "FADE_TO_HOME"
                    self.state_timer = 0.0
                    audio.play_confirm()
                    audio.stop_bgm(fade_sec=0.45)
                    return "CLICK"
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
        scaled = pygame.transform.scale(sub, (WIDTH, HEIGHT))
        screen.blit(scaled, (0, 0))

    def _wrap_text(self, font, text, max_w):
        words = text.split(" ")
        lines = []
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            if font.size(test)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def _draw_scroll_box(self, screen):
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

        if self.scroll_anim < 0.85 or self.state != "DIALOGUE":
            return

        inner_x = sx + lw + 6
        inner_r = sx + lw + inner_w - 6

        tag = pygame.Rect(inner_x, sy - 10, 78, 24)
        pygame.draw.rect(screen, (36, 18, 12), tag.inflate(4, 4), border_radius=3)
        pygame.draw.rect(screen, (132, 56, 42), tag, border_radius=2)
        pygame.draw.rect(screen, (226, 186, 118), tag, width=2, border_radius=2)
        name_surf = self.name_font.render("LADY", True, (255, 244, 220))
        screen.blit(name_surf, (tag.centerx - name_surf.get_width() // 2, tag.centery - name_surf.get_height() // 2))

        cur_line = self.lines[self.line_idx]
        visible = cur_line[: int(self.shown_chars)]
        y = sy + 42
        for line in self._wrap_text(self.dialog_font, visible, inner_w - 24):
            text_surf = self.dialog_font.render(line, True, (46, 28, 18))
            screen.blit(text_surf, (inner_x + 4, y))
            y += 26

        if self.shown_chars >= len(cur_line):
            pulse = 155 + int(math.sin(self.time * 5.0) * 80)
            prompt = self.small_font.render("[ Click / Space ]", True, (118, 72, 36))
            prompt.set_alpha(pulse)
            screen.blit(prompt, (inner_r - prompt.get_width() - 6, sy + sh - 34))

    def draw(self, screen, round_mgr):
        if self.state in ("WALK_IN", "SCROLL_OPEN", "DIALOGUE", "SCROLL_CLOSE", "FADE_TO_ALLEY"):
            self.scene_surf.blit(self.bg, (0, 0))
            self.scene_surf.blit(self.patrons["left"][self.p_idx], (48, 286))
            self.scene_surf.blit(self.patrons["right"][self.p_idx], (WIDTH - self.patron_w - 48, 286))

            frames = self.lady_anims[self.lady_state]
            lady_frame = frames[self.l_idx % len(frames)]
            walk_bob = int(abs(math.sin(self.time * 10.0)) * 6) if self.state == "WALK_IN" else 0
            lx = int(self.lady_x - lady_frame.get_width() // 2)
            ly = 265 - walk_bob
            self.scene_surf.blit(lady_frame, (lx, ly))

            self.scene_surf.blit(self.fg, (0, 0))

            flicker = 10 + int(math.sin(self.time * 6.5) * 3)
            self.glow_surf.fill((255, 184, 92, max(4, flicker)))
            self.scene_surf.blit(self.glow_surf, (0, 0))

            self._blit_camera(screen)
            self._draw_scroll_box(screen)

        else:
            screen.blit(self.alley_frames[self.alley_idx], (0, 0))

            top_grad = pygame.Surface((WIDTH, 175), pygame.SRCALPHA)
            top_grad.fill((10, 10, 16, 145))
            screen.blit(top_grad, (0, 0))

            title = self.title_font.render("EVICTED", True, FAIL_COLOR)
            shadow = self.title_font.render("EVICTED", True, (12, 8, 12))
            tx = WIDTH // 2 - title.get_width() // 2
            screen.blit(shadow, (tx + 3, 34 + 3))
            screen.blit(title, (tx, 34))

            sub = self.sub_font.render(
                f"DAY {round_mgr.round_number}   |   BILL: {round_mgr.bill}g   |   HAD: {round_mgr.total_coins}g",
                True,
                (212, 206, 198),
            )
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 92))

            caption = self.small_font.render(
                "Just two hands left in the rain...",
                True,
                (156, 166, 184),
            )
            screen.blit(caption, (WIDTH // 2 - caption.get_width() // 2, 124))

            if self.state in ("ALLEY_LOOP", "FADE_TO_HOME"):
                bg = (68, 46, 38) if self.restart_hovered else (34, 28, 34)
                border = GOLD_COLOR if self.restart_hovered else (132, 118, 108)
                pygame.draw.rect(screen, (12, 10, 14), self.btn_restart.inflate(4, 4), border_radius=5)
                pygame.draw.rect(screen, bg, self.btn_restart, border_radius=4)
                pygame.draw.rect(screen, border, self.btn_restart, width=2, border_radius=4)
                r_txt = self.sub_font.render("NEXT  >", True, GOLD_COLOR if self.restart_hovered else TEXT_COLOR)
                screen.blit(
                    r_txt,
                    (self.btn_restart.centerx - r_txt.get_width() // 2, self.btn_restart.centery - r_txt.get_height() // 2 + 1),
                )

        if self.fade_alpha > 1.0:
            fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fade.fill((10, 10, 14, int(self.fade_alpha)))
            screen.blit(fade, (0, 0))