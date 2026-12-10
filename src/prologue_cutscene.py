"""Prologue origin cutscene: from mighty knight under the lunar eclipse to living floating hand."""

import json
import math
import os
import random

try:
    import pygame
except ImportError:
    pygame = None

from audio import audio
from fonts import get_font
from settings import ASSETS_DIR, GOLD_COLOR, HEIGHT, TEXT_COLOR, WIDTH

PROLOGUE_SLIDES = [
    {
        "id": "knight",
        "image": "prologue_knight.png",
        "title": "THE OATH OF STEEL",
        "accent": (196, 212, 224),
        "mote_color": (208, 220, 232),
        "zoom_start": 1.00,
        "zoom_end": 1.08,
        "pan_start": (0.50, 0.50),
        "pan_end": (0.53, 0.46),
        "flash_color": None,
        "shake_strength": 0.0,
        "sfx": None,
        "lines": [
            "Once, you marched in full steel and glory—a mighty knight sworn to stand unbroken beneath a pale moon.",
            "None could match your strength. Yet high above the silent pines, something ancient was already watching.",
        ],
    },
    {
        "id": "eclipse",
        "image": "prologue_eclipse.png",
        "title": "THE LUNAR ECLIPSE",
        "accent": (236, 98, 82),
        "mote_color": (244, 112, 78),
        "zoom_start": 1.00,
        "zoom_end": 1.10,
        "pan_start": (0.50, 0.36),
        "pan_end": (0.50, 0.44),
        "flash_color": (210, 42, 34),
        "shake_strength": 10.0,
        "sfx": "day_end_bell",
        "lines": [
            "Before long, the moon turned black. In a heartbeat, crimson tethers dragged your body skyward beneath the eclipse.",
            "A silent crowd in pale masks gathered below—watching without a word as your strength was pinned in place.",
        ],
    },
    {
        "id": "swarm",
        "image": "prologue_swarm.png",
        "title": "THE HARVEST",
        "accent": (242, 178, 86),
        "mote_color": (238, 128, 72),
        "zoom_start": 1.12,
        "zoom_end": 1.01,
        "pan_start": (0.50, 0.44),
        "pan_end": (0.50, 0.50),
        "lift_y": (0.0, 185.0),
        "flash_color": (190, 48, 36),
        "shake_strength": 7.5,
        "sfx": "bill_failed",
        "lines": [
            "They reached out from the dark as one. Piece by piece, they tore away your armor, your limbs—every part of who you were...",
            "...leaving only a single living hand behind upon the cold stone.",
        ],
    },
    {
        "id": "hand_crawl",
        "image": "prologue_hand_crawl.png",
        "title": "CURSE OR BLESSING",
        "accent": (246, 206, 118),
        "mote_color": (248, 212, 122),
        "zoom_start": 1.00,
        "zoom_end": 1.06,
        "pan_start": (0.50, 0.50),
        "pan_end": (0.50, 0.54),
        "lift_y": (115.0, 130.0),
        "flash_color": None,
        "shake_strength": 0.0,
        "sfx": None,
        "lines": [
            "Yet you did not die. Curse or blessing, will refused to fade—your hand rose, trembling, floating above the earth.",
            "Dragging yourself across mud and roots through the endless dark, strength finally gave out... and you fell to rest.",
        ],
    },
]

BEDROOM_LINES = [
    "Oh, good—you're finally awake. I found you collapsed outside the guild steps, half-buried in mud.",
    "I patched up your cuff and lent you a bed for the night, even if you really are just a floating hand.",
    "Still, you can't keep staying here rent-free. Hands or not, you'll have to work your ass off to pay your tab.",
    "The clearing outside is crawling with slimes every morning. Go smash them flat and bring back enough gold before sundown.",
    "Pay tonight's bill and you keep your room—and maybe grow stronger along the way. Now get out there, Hand!",
]


def compute_ken_burns_crop(width, height, zoom, pan_x, pan_y):
    """Return integer (x, y, w, h) crop rect for smooth pan-and-zoom camera motion."""
    z = max(1.0, float(zoom))
    cw = max(1, int(round(width / z)))
    ch = max(1, int(round(height / z)))
    cx = int(round(width * pan_x - cw * 0.5))
    cy = int(round(height * pan_y - ch * 0.5))
    cx = max(0, min(width - cw, cx))
    cy = max(0, min(height - ch, cy))
    return cx, cy, cw, ch


class PrologueCutscene:
    """Two-act intro cutscene: Eclipse origin slides -> Guild bedroom wake-up with Lady."""

    def __init__(self, headless=False):
        self.headless = headless
        self.time = 0.0
        self.state = "SLIDE_FADE_IN"
        # States:
        # SLIDE_FADE_IN -> SLIDE_SHOW -> SLIDE_FADE_OUT -> (next slide or BLACK_REST)
        # BLACK_REST -> BED_FADE_IN -> LADY_WALK_IN -> BED_SCROLL_OPEN -> BED_DIALOGUE -> BED_SCROLL_CLOSE -> FADE_TO_GAME
        self.state_timer = 0.0
        self.slide_idx = 0
        self.line_idx = 0
        self.shown_chars = 0.0
        self.type_speed = 42.0
        self._prev_shown_int = 0
        self.slide_elapsed = 0.0

        self.fade_alpha = 255.0
        self.flash_alpha = 0.0
        self.flash_color = (210, 42, 34)
        self.shake_timer = 0.0
        self.shake_strength = 0.0

        # Bedroom actors
        self.lady_x = WIDTH * 0.90
        self.lady_state = "idle"
        self.l_idx = 0
        self.l_timer = 0.0
        self._step_timer = 0.0
        self.scroll_anim = 0.0
        self.slide_scroll_anim = 0.0
        self.slide_lift_y = 0.0
        self.hand_wake_t = 0.0

        self.skip_rect = pygame.Rect(WIDTH - 134, 16, 118, 32) if pygame is not None else None
        self.skip_hovered = False
        self._prev_skip_hovered = False

        rng = random.Random(404)
        self.motes = [
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "vx": rng.uniform(-10, 10),
                "vy": rng.uniform(10, 30),
                "size": rng.choice([2, 3, 4]),
                "phase": rng.uniform(0, math.tau),
            }
            for _ in range(34)
        ]

        self.slide_images = {}
        self.bedroom_bg = None
        self.hand_sprite = None
        self.lady_anims = {}
        self.lady_fps = {"idle": 4, "talk": 8}
        self.scroll_left = None
        self.scroll_mid = None
        self.scroll_right = None
        self.scene_surf = None
        self.vignette = None
        self.candle_glow = None
        self.hand_aura = None

        if not headless and pygame is not None:
            self._load_assets()
            self.tag_font = get_font(12, bold=True)
            self.title_font = get_font(15, bold=True)
            self.dialog_font = get_font(17, bold=True)
            self.name_font = get_font(16, bold=True)
            self.small_font = get_font(13, bold=True)

    def _load_assets(self):
        for slide in PROLOGUE_SLIDES:
            path = os.path.join(ASSETS_DIR, slide["image"])
            img = pygame.image.load(path).convert()
            if img.get_size() != (WIDTH, HEIGHT):
                img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
            self.slide_images[slide["id"]] = img

        bed_path = os.path.join(ASSETS_DIR, "prologue_bedroom.png")
        bed = pygame.image.load(bed_path).convert()
        if bed.get_size() != (WIDTH, HEIGHT):
            bed = pygame.transform.smoothscale(bed, (WIDTH, HEIGHT))
        self.bedroom_bg = bed

        # Load relaxed player hand sprite for waking up on the bed pillow
        cursor_meta_path = os.path.join(ASSETS_DIR, "cursor_hand_sheet.json")
        with open(cursor_meta_path, "r", encoding="utf-8") as f:
            cmeta = json.load(f)
        csheet = pygame.image.load(os.path.join(ASSETS_DIR, cmeta["image"])).convert_alpha()
        fw, fh = cmeta["frame_width"], cmeta["frame_height"]
        open_hand = csheet.subsurface((0, 0, fw, fh)).copy()
        self.hand_sprite = pygame.transform.scale(open_hand, (int(fw * 1.45), int(fh * 1.45)))

        # Load Lady sprite sheet matching Guild Hall & Game Over
        with open(os.path.join(ASSETS_DIR, "lady_sheet.json"), "r", encoding="utf-8") as f:
            lmeta = json.load(f)
        lsheet = pygame.image.load(os.path.join(ASSETS_DIR, lmeta["image"])).convert_alpha()
        lfw, lfh = lmeta["frame_width"], lmeta["frame_height"]
        lscale = 1.50
        self.lady_anims = {}
        self.lady_fps = {}
        for name, info in lmeta["animations"].items():
            row = info["row"]
            self.lady_fps[name] = info["fps"]
            self.lady_anims[name] = [
                pygame.transform.scale(
                    lsheet.subsurface((i * lfw, row * lfh, lfw, lfh)).copy(),
                    (int(lfw * lscale), int(lfh * lscale)),
                )
                for i in range(info["frames"])
            ]

        self.scroll_left = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_left.png")).convert_alpha()
        self.scroll_mid = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_mid.png")).convert_alpha()
        self.scroll_right = pygame.image.load(os.path.join(ASSETS_DIR, "ui_scroll_right.png")).convert_alpha()
        self.scene_surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.vignette = self._build_vignette()
        self.candle_glow = self._build_radial_glow(320, (255, 196, 102), max_alpha=48)
        self.hand_aura = self._build_radial_glow(148, (255, 222, 134), max_alpha=38)

    def _build_radial_glow(self, size, rgb, max_alpha=64):
        sz = 64
        surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c = sz * 0.5
        for y in range(sz):
            for x in range(sz):
                d = math.hypot(x - c, y - c) / c
                if d < 1.0:
                    a = int(((1.0 - d) ** 2.2) * max_alpha)
                    surf.set_at((x, y), (*rgb, a))
        return pygame.transform.smoothscale(surf, (size, size))

    def _build_vignette(self):
        vw, vh = 160, 90
        surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
        cx, cy = vw * 0.5, vh * 0.48
        for y in range(vh):
            for x in range(vw):
                d = math.hypot((x - cx) / (vw * 0.54), (y - cy) / (vh * 0.56))
                if d > 0.45:
                    a = min(200, int(((d - 0.45) / 0.72) ** 1.65 * 200))
                    surf.set_at((x, y), (8, 6, 10, a))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))

    def _set_lady_state(self, state):
        if self.lady_state != state:
            self.lady_state = state
            self.l_idx = 0
            self.l_timer = 0.0

    def start(self):
        self.time = 0.0
        self.state = "SLIDE_FADE_IN"
        self.state_timer = 0.0
        self.slide_idx = 0
        self.line_idx = 0
        self.shown_chars = 0.0
        self._prev_shown_int = 0
        self.slide_elapsed = 0.0

        self.fade_alpha = 255.0
        self.flash_alpha = 0.0
        self.shake_timer = 0.0
        self.shake_strength = 0.0

        self.lady_x = WIDTH * 0.90
        self.lady_state = "idle"
        self.l_idx = 0
        self.l_timer = 0.0
        self._step_timer = 0.0
        self.scroll_anim = 0.0
        self.slide_scroll_anim = 0.0
        self.slide_lift_y = self._target_slide_lift(0, 0)
        self.hand_wake_t = 0.0
        self.skip_hovered = False
        self._prev_skip_hovered = False

        audio.set_bgm_duck(0.82)
        audio.play_bgm("gameover", fade_sec=1.2)
        self._trigger_slide_fx(0)

    def _target_slide_lift(self, slide_idx, line_idx):
        lifts = PROLOGUE_SLIDES[slide_idx].get("lift_y")
        if not lifts:
            return 0.0
        return float(lifts[min(line_idx, len(lifts) - 1)])

    def _trigger_slide_fx(self, idx):
        slide = PROLOGUE_SLIDES[idx]
        if slide["flash_color"] is not None:
            self.flash_color = slide["flash_color"]
            self.flash_alpha = 185.0
        if slide["shake_strength"] > 0.0:
            self.shake_strength = slide["shake_strength"]
            self.shake_timer = 0.42
        if slide["sfx"]:
            audio.play(slide["sfx"])

    def request_skip(self):
        if self.state == "FADE_TO_GAME":
            return
        self.state = "FADE_TO_GAME"
        self.state_timer = 0.0
        audio.play_confirm()
        audio.stop_bgm(fade_sec=0.45)

    def current_line_text(self):
        if self.state in ("SLIDE_FADE_IN", "SLIDE_SHOW", "SLIDE_FADE_OUT"):
            lines = PROLOGUE_SLIDES[self.slide_idx]["lines"]
            return lines[min(self.line_idx, len(lines) - 1)]
        if self.state == "BED_DIALOGUE":
            return BEDROOM_LINES[min(self.line_idx, len(BEDROOM_LINES) - 1)]
        return ""

    def advance(self):
        """Advance typewriter text or transition to the next line/scene."""
        if self.state == "SLIDE_FADE_IN":
            self.fade_alpha = 0.0
            self.slide_scroll_anim = 1.0
            self.state = "SLIDE_SHOW"
            self.state_timer = 0.0
            return "CLICK"

        if self.state == "SLIDE_SHOW":
            self.slide_scroll_anim = 1.0
            cur_line = self.current_line_text()
            if self.shown_chars < len(cur_line):
                self.shown_chars = float(len(cur_line))
                self._prev_shown_int = len(cur_line)
                audio.play_click()
            else:
                lines = PROLOGUE_SLIDES[self.slide_idx]["lines"]
                if self.line_idx + 1 < len(lines):
                    self.line_idx += 1
                    self.shown_chars = 0.0
                    self._prev_shown_int = 0
                    audio.play_click()
                else:
                    self.state = "SLIDE_FADE_OUT"
                    self.state_timer = 0.0
                    audio.play_click()
            return "CLICK"

        if self.state == "BED_DIALOGUE":
            cur_line = BEDROOM_LINES[self.line_idx]
            if self.shown_chars < len(cur_line):
                self.shown_chars = float(len(cur_line))
                self._prev_shown_int = len(cur_line)
                self._set_lady_state("idle")
                audio.play_click()
            else:
                if self.line_idx + 1 < len(BEDROOM_LINES):
                    self.line_idx += 1
                    self.shown_chars = 0.0
                    self._prev_shown_int = 0
                    self._set_lady_state("talk")
                    audio.play_click()
                else:
                    self.state = "BED_SCROLL_CLOSE"
                    self.state_timer = 0.0
                    self._set_lady_state("idle")
                    audio.play("scroll_close")
            return "CLICK"

        return None

    def handle_event(self, event):
        if pygame is None or self.state == "FADE_TO_GAME":
            return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.request_skip()
                return "SKIP"
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                return self.advance()

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.skip_rect is not None and self.skip_rect.collidepoint(event.pos):
                self.request_skip()
                return "SKIP"
            return self.advance()

        return None

    def update(self, dt, mouse_pos=None):
        dt_c = min(dt, 0.05)
        self.time += dt_c
        self.state_timer += dt_c

        if self.flash_alpha > 0.0:
            self.flash_alpha = max(0.0, self.flash_alpha - dt_c * 340.0)
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt_c)

        for m in self.motes:
            m["y"] -= m["vy"] * dt_c
            m["x"] += (m["vx"] + math.sin(self.time * 1.4 + m["phase"]) * 8.0) * dt_c
            if m["y"] < -10:
                m["y"] = HEIGHT + 10
                m["x"] = (m["x"] + 97.0) % WIDTH

        if mouse_pos is not None and self.skip_rect is not None and self.state != "FADE_TO_GAME":
            self.skip_hovered = self.skip_rect.collidepoint(mouse_pos)
            if self.skip_hovered and not self._prev_skip_hovered:
                audio.play_hover()
            self._prev_skip_hovered = self.skip_hovered
        else:
            self.skip_hovered = False
            self._prev_skip_hovered = False

        if self.state in ("SLIDE_FADE_IN", "SLIDE_SHOW", "SLIDE_FADE_OUT"):
            self.slide_elapsed += dt_c
            target_lift = self._target_slide_lift(self.slide_idx, self.line_idx)
            self.slide_lift_y += (target_lift - self.slide_lift_y) * min(1.0, dt_c * 4.5)

        if self.state == "SLIDE_FADE_IN":
            self.fade_alpha = max(0.0, self.fade_alpha - dt_c * 240.0)
            if self.fade_alpha <= 140.0:
                if self.slide_scroll_anim == 0.0:
                    audio.play("scroll_open")
                self.slide_scroll_anim = min(1.0, self.slide_scroll_anim + dt_c * 3.0)
            if self.fade_alpha <= 0.0:
                self.state = "SLIDE_SHOW"
                self.state_timer = 0.0

        elif self.state == "SLIDE_SHOW":
            if self.slide_scroll_anim < 1.0:
                self.slide_scroll_anim = min(1.0, self.slide_scroll_anim + dt_c * 3.0)
            if self.slide_scroll_anim >= 0.85:
                cur_line = self.current_line_text()
                if self.shown_chars < len(cur_line):
                    self.shown_chars = min(float(len(cur_line)), self.shown_chars + self.type_speed * dt_c)

        elif self.state == "SLIDE_FADE_OUT":
            if self.slide_scroll_anim == 1.0:
                audio.play("scroll_close")
            self.slide_scroll_anim = max(0.0, self.slide_scroll_anim - dt_c * 3.4)
            is_last_slide = self.slide_idx >= len(PROLOGUE_SLIDES) - 1
            fade_speed = 160.0 if is_last_slide else 280.0
            self.fade_alpha = min(255.0, self.fade_alpha + dt_c * fade_speed)
            if self.fade_alpha >= 255.0:
                if not is_last_slide:
                    self.slide_idx += 1
                    self.line_idx = 0
                    self.shown_chars = 0.0
                    self._prev_shown_int = 0
                    self.slide_elapsed = 0.0
                    self.slide_scroll_anim = 0.0
                    self.slide_lift_y = self._target_slide_lift(self.slide_idx, 0)
                    self.state = "SLIDE_FADE_IN"
                    self.state_timer = 0.0
                    self._trigger_slide_fx(self.slide_idx)
                else:
                    # Slowly fell to rest & fade black before waking up in bed
                    self.state = "BLACK_REST"
                    self.state_timer = 0.0
                    audio.stop_bgm(fade_sec=0.75)

        elif self.state == "BLACK_REST":
            self.fade_alpha = 255.0
            if self.state_timer >= 0.85:
                self.state = "BED_FADE_IN"
                self.state_timer = 0.0
                self.lady_x = WIDTH * 0.92
                self._set_lady_state("idle")
                self.hand_wake_t = 0.0
                self.line_idx = 0
                self.shown_chars = 0.0
                self._prev_shown_int = 0
                audio.set_bgm_duck(0.88)
                audio.play_bgm("guild", fade_sec=1.1)

        elif self.state in ("BED_FADE_IN", "LADY_WALK_IN", "BED_SCROLL_OPEN", "BED_DIALOGUE", "BED_SCROLL_CLOSE"):
            self.hand_wake_t = min(1.0, self.hand_wake_t + dt_c * 0.85)
            self._update_lady_anim(dt_c)

            if self.state == "BED_FADE_IN":
                self.fade_alpha = max(0.0, self.fade_alpha - dt_c * 175.0)
                if self.fade_alpha <= 0.0 and self.state_timer >= 1.25:
                    self.state = "LADY_WALK_IN"
                    self.state_timer = 0.0
                    self._step_timer = 0.0
                    audio.play("door_close")

            elif self.state == "LADY_WALK_IN":
                walk_dur = 1.15
                t = min(1.0, self.state_timer / walk_dur)
                eased = 1.0 - (1.0 - t) ** 3
                self.lady_x = WIDTH * 0.92 + (WIDTH * 0.67 - WIDTH * 0.92) * eased
                self._step_timer += dt_c
                if self._step_timer >= 0.30 and t < 0.92:
                    self._step_timer -= 0.30
                    audio.play("footstep")
                if t >= 1.0:
                    self.state = "BED_SCROLL_OPEN"
                    self.state_timer = 0.0
                    self.scroll_anim = 0.0
                    audio.play("scroll_open")

            elif self.state == "BED_SCROLL_OPEN":
                self.scroll_anim = min(1.0, self.scroll_anim + dt_c * 2.8)
                if self.scroll_anim >= 1.0:
                    self.state = "BED_DIALOGUE"
                    self.state_timer = 0.0
                    self.line_idx = 0
                    self.shown_chars = 0.0
                    self._prev_shown_int = 0
                    self._set_lady_state("talk")

            elif self.state == "BED_DIALOGUE":
                cur_line = BEDROOM_LINES[self.line_idx]
                if self.shown_chars < len(cur_line):
                    self.shown_chars = min(float(len(cur_line)), self.shown_chars + self.type_speed * dt_c)
                    cur_int = int(self.shown_chars)
                    if cur_int > self._prev_shown_int:
                        ch = cur_line[cur_int - 1]
                        if ch.isalnum():
                            audio.play_lady_talk(sad=False)
                        self._prev_shown_int = cur_int
                    self._set_lady_state("talk")
                else:
                    self._set_lady_state("idle")

            elif self.state == "BED_SCROLL_CLOSE":
                self._set_lady_state("idle")
                self.scroll_anim = max(0.0, self.scroll_anim - dt_c * 3.2)
                if self.scroll_anim <= 0.0:
                    self.state = "FADE_TO_GAME"
                    self.state_timer = 0.0
                    audio.play("dawn_chime")
                    audio.stop_bgm(fade_sec=0.55)

        elif self.state == "FADE_TO_GAME":
            self.fade_alpha = min(255.0, self.fade_alpha + dt_c * 340.0)
            if self.fade_alpha >= 255.0:
                audio.set_bgm_duck(1.0)
                return "DONE"

        return None

    def _update_lady_anim(self, dt):
        if not self.lady_anims:
            return
        self.l_timer += dt
        fps = max(1, self.lady_fps.get(self.lady_state, 4))
        dur = 1.0 / fps
        if self.l_timer >= dur:
            self.l_timer -= dur
            frames = self.lady_anims.get(self.lady_state) or []
            if frames:
                self.l_idx = (self.l_idx + 1) % len(frames)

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

    def _draw_skip_button(self, screen):
        if self.state == "FADE_TO_GAME":
            return
        rect = self.skip_rect
        pygame.draw.rect(screen, (14, 10, 10), rect.inflate(4, 4), border_radius=6)
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        bg = (72, 48, 34, 236) if self.skip_hovered else (38, 26, 20, 222)
        pygame.draw.rect(surf, bg, (0, 0, rect.w, rect.h), border_radius=5)
        pygame.draw.line(surf, (112, 82, 58, 160), (4, 3), (rect.w - 5, 3), 2)
        screen.blit(surf, rect.topleft)
        border = GOLD_COLOR if self.skip_hovered else (186, 148, 82)
        pygame.draw.rect(screen, border, rect, width=2, border_radius=5)

        col = GOLD_COLOR if self.skip_hovered else (242, 226, 194)
        lbl = self.small_font.render("SKIP  [ESC]", True, col)
        screen.blit(lbl, (rect.centerx - lbl.get_width() // 2, rect.centery - lbl.get_height() // 2 + 1))

    def _draw_scroll_bar(self, screen, anim, tag_label, tag_bg, cur_line, show_text, show_prompt):
        if anim <= 0.01:
            return
        eased = 1.0 - (1.0 - anim) ** 3

        lw = self.scroll_left.get_width()
        rw = self.scroll_right.get_width()
        sh = self.scroll_left.get_height()

        max_inner_w = 720
        inner_w = int(max_inner_w * eased)
        total_w = lw + inner_w + rw
        sx = (WIDTH - total_w) // 2
        sy = HEIGHT - sh - 16

        if inner_w > 0:
            mid_scaled = pygame.transform.scale(self.scroll_mid, (inner_w, sh))
            screen.blit(mid_scaled, (sx + lw, sy))
        screen.blit(self.scroll_left, (sx, sy))
        screen.blit(self.scroll_right, (sx + lw + inner_w, sy))

        if anim < 0.85 or not show_text:
            return

        inner_x = sx + lw + 8
        inner_r = sx + lw + inner_w - 8

        name_surf = self.name_font.render(tag_label, True, (255, 244, 220))
        tag_w = max(82, name_surf.get_width() + 26)
        tag = pygame.Rect(inner_x, sy - 10, tag_w, 24)
        pygame.draw.rect(screen, (36, 18, 12), tag.inflate(4, 4), border_radius=3)
        pygame.draw.rect(screen, tag_bg, tag, border_radius=2)
        pygame.draw.rect(screen, (226, 186, 118), tag, width=2, border_radius=2)
        screen.blit(name_surf, (tag.centerx - name_surf.get_width() // 2, tag.centery - name_surf.get_height() // 2))

        visible = cur_line[: int(self.shown_chars)]
        y = sy + 40
        for line in self._wrap_text(self.dialog_font, visible, inner_w - 26):
            text_surf = self.dialog_font.render(line, True, (46, 28, 18))
            screen.blit(text_surf, (inner_x + 4, y))
            y += 26

        if show_prompt and self.shown_chars >= len(cur_line):
            pulse = 155 + int(math.sin(self.time * 5.0) * 80)
            prompt = self.small_font.render("[ Click / Space ]", True, (118, 72, 36))
            prompt.set_alpha(pulse)
            screen.blit(prompt, (inner_r - prompt.get_width() - 6, sy + sh - 34))

    def _draw_slide_act(self, screen):
        slide = PROLOGUE_SLIDES[self.slide_idx]
        img = self.slide_images[slide["id"]]

        # Full-bleed smooth Ken Burns drift (no black letterbox bars)
        t_kb = min(1.0, self.slide_elapsed / 9.5)
        eased = t_kb * (2.0 - t_kb)
        zoom = slide["zoom_start"] + (slide["zoom_end"] - slide["zoom_start"]) * eased
        px = slide["pan_start"][0] + (slide["pan_end"][0] - slide["pan_start"][0]) * eased
        py = slide["pan_start"][1] + (slide["pan_end"][1] - slide["pan_start"][1]) * eased

        cx, cy, cw, ch = compute_ken_burns_crop(WIDTH, HEIGHT, zoom, px, py)
        sub = img.subsurface((cx, cy, cw, ch))
        scaled = pygame.transform.smoothscale(sub, (WIDTH, HEIGHT))

        ox, oy = 0, 0
        if self.shake_timer > 0.0:
            amp = self.shake_strength * (self.shake_timer / 0.42)
            ox = int(math.sin(self.time * 62.0) * amp)
            oy = int(math.cos(self.time * 54.0) * amp * 0.7)

        lift = int(round(self.slide_lift_y))
        screen.fill((6, 5, 8))
        screen.blit(scaled, (ox, oy - lift))
        if lift > 0:
            # Seamlessly extend the dark lower ground strip behind the parchment scroll
            strip_h = 18
            bottom_strip = scaled.subsurface((0, HEIGHT - strip_h, WIDTH, strip_h))
            ext = pygame.transform.smoothscale(bottom_strip, (WIDTH, lift + 4))
            screen.blit(ext, (ox, oy + HEIGHT - lift))
            shade = pygame.Surface((WIDTH, lift + 12), pygame.SRCALPHA)
            shade.fill((6, 5, 8, 120))
            screen.blit(shade, (0, HEIGHT - lift - 8))

        # Drifting atmospheric motes / embers
        m_col = slide["mote_color"]
        for m in self.motes:
            pygame.draw.rect(screen, m_col, (int(m["x"]), int(m["y"]), m["size"], m["size"]))

        screen.blit(self.vignette, (0, 0))

        if self.flash_alpha > 2.0:
            fl = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fl.fill((*self.flash_color, int(min(255.0, self.flash_alpha))))
            screen.blit(fl, (0, 0))

        cur_line = self.current_line_text()
        self._draw_scroll_bar(
            screen,
            anim=self.slide_scroll_anim,
            tag_label=slide["title"],
            tag_bg=(76, 44, 34),
            cur_line=cur_line,
            show_text=(self.state == "SLIDE_SHOW"),
            show_prompt=(self.state == "SLIDE_SHOW"),
        )

    def _draw_bedroom_scroll(self, screen):
        cur_line = BEDROOM_LINES[self.line_idx] if self.line_idx < len(BEDROOM_LINES) else ""
        self._draw_scroll_bar(
            screen,
            anim=self.scroll_anim,
            tag_label="LADY",
            tag_bg=(132, 56, 42),
            cur_line=cur_line,
            show_text=(self.state == "BED_DIALOGUE"),
            show_prompt=(self.state == "BED_DIALOGUE"),
        )

    def _draw_bedroom_act(self, screen):
        self.scene_surf.blit(self.bedroom_bg, (0, 0))

        # Soft flickering radial candlelight over the bedside crate
        flicker = 0.90 + math.sin(self.time * 8.2) * 0.07 + math.sin(self.time * 15.0) * 0.03
        gw = int(self.candle_glow.get_width() * flicker)
        gh = int(self.candle_glow.get_height() * flicker)
        c_glow = pygame.transform.smoothscale(self.candle_glow, (gw, gh))
        self.scene_surf.blit(c_glow, (1024 - gw // 2, 405 - gh // 2))

        # Soft pale morning shaft coming from the left window
        shaft = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.polygon(shaft, (190, 212, 232, 16), [(165, 165), (345, 210), (545, 560), (240, 560)])
        self.scene_surf.blit(shaft, (0, 0))

        # Our living floating hand waking up gently above the pillow on the bed
        wake_eased = 1.0 - (1.0 - self.hand_wake_t) ** 3
        bob = math.sin(self.time * 2.8) * 5.5 * wake_eased
        hx = 500
        hy = int(438 - wake_eased * 22.0 + bob)

        # Soft contact shadow on the pillow beneath the floating hand
        sh_w = int(68 - wake_eased * 10)
        sh = pygame.Surface((sh_w, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (18, 12, 10, 120), (0, 0, sh_w, 16))
        self.scene_surf.blit(sh, (hx - sh_w // 2, 448))

        # Smooth radial living aura around the hand
        aura_scale = 0.92 + math.sin(self.time * 3.4) * 0.08
        aw = int(self.hand_aura.get_width() * aura_scale)
        ah = int(self.hand_aura.get_height() * aura_scale)
        aura = pygame.transform.smoothscale(self.hand_aura, (aw, ah))
        self.scene_surf.blit(aura, (hx - aw // 2, hy - ah // 2))

        hand_rot = pygame.transform.rotate(self.hand_sprite, math.sin(self.time * 1.9) * 5.0 - 8.0)
        self.scene_surf.blit(hand_rot, hand_rot.get_rect(center=(hx, hy)))

        # Lady enters from the right door and stands beside the bed
        if self.state != "BED_FADE_IN" or self.state_timer > 1.2:
            frames = self.lady_anims[self.lady_state]
            lady_frame = frames[self.l_idx % len(frames)]
            walk_bob = int(abs(math.sin(self.time * 10.5)) * 6) if self.state == "LADY_WALK_IN" else 0
            lx = int(self.lady_x - lady_frame.get_width() // 2)
            ly = 236 - walk_bob
            self.scene_surf.blit(lady_frame, (lx, ly))

        screen.blit(self.scene_surf, (0, 0))
        screen.blit(self.vignette, (0, 0))
        self._draw_bedroom_scroll(screen)

    def draw(self, screen):
        if pygame is None:
            return

        if self.state in ("SLIDE_FADE_IN", "SLIDE_SHOW", "SLIDE_FADE_OUT"):
            self._draw_slide_act(screen)
        elif self.state == "BLACK_REST":
            screen.fill((6, 5, 8))
        elif self.state in ("BED_FADE_IN", "LADY_WALK_IN", "BED_SCROLL_OPEN", "BED_DIALOGUE", "BED_SCROLL_CLOSE"):
            self._draw_bedroom_act(screen)
        elif self.state == "FADE_TO_GAME":
            if self.slide_idx < len(PROLOGUE_SLIDES) and self.scroll_anim <= 0.0 and self.hand_wake_t <= 0.0:
                self._draw_slide_act(screen)
            else:
                self._draw_bedroom_act(screen)

        self._draw_skip_button(screen)

        if self.fade_alpha > 1.0:
            fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fade.fill((6, 5, 8, int(min(255.0, self.fade_alpha))))
            screen.blit(fade, (0, 0))
