"""Prologue origin cutscene:
Act I  — Stationary camera watching a giant Fear & Hunger skin-and-bone clock slowly turn
         through 12 (Sun) -> 3 (Eclipse) -> 6 (Reaching Hand) -> 9 (Tree), pure visuals & sound.
Act II — Fullscreen pixel-art parchment letter matching Lady's pre-battle note style, slowly
         writing out the aftermath before bridging into Day 1.
"""

import math
import os
import random

try:
    import pygame
except ImportError:
    pygame = None

from audio import audio
from fonts import get_font
from settings import ASSETS_DIR, GOLD_COLOR, HEIGHT, WIDTH

# ---------------------------------------------------------------------------
# Fear & Hunger Dark-Fantasy Palette & Lady's Note Pixel Ink Palette
# ---------------------------------------------------------------------------

INK_BG = (8, 5, 7)
BRUISE_TINT = (42, 16, 26)
EMBER_GOLD = (242, 194, 116)
EMBER_HALO = (176, 98, 46)
BONE_LIGHT = (216, 196, 154)

# Exact ink palette from src/intro.py (Lady's pre-battle note)
NOTE_INK_DARK = (42, 26, 18)
NOTE_INK_MID = (72, 46, 30)
NOTE_INK_SOFT = (112, 78, 52)
NOTE_INK_CRIMSON = (148, 36, 28)
NOTE_RULE_COL = (158, 126, 86)

PROLOGUE_ASSETS = [
    "prologue_flesh_clock.png",
    "prologue_bone_pointer.png",
    "prologue_letter_parchment.png",
]

# Stationary camera coordinates for the monumental turning clock wheel (960x960)
WHEEL_CENTER_X = WIDTH // 2
WHEEL_CENTER_Y = 588
ZENITH_MEDALLION_Y = 304  # Top cardinal medallion sits right here (588 - 284 = 304)
POINTER_TOP_Y = 26

# Slow, deliberate Act I timeline — pure visuals and sound, zero text.
# Wheel rotates counter-clockwise (0 -> 90 -> 180 -> 270 deg) so 12 -> 3 -> 6 -> 9
# each turn slowly UP to the stationary top zenith upright.
CLOCK_PHASES = [
    ("CLOCK_FADE_IN", 3.2),
    ("HOUR_12_SUN", 3.8),
    ("TURN_12_TO_3", 4.2),
    ("HOUR_3_ECLIPSE", 3.8),
    ("TURN_3_TO_6", 4.0),
    ("HOUR_6_HAND", 3.8),
    ("TURN_6_TO_9", 4.0),
    ("HOUR_9_TREE", 3.8),
    ("CLOCK_TO_LETTER", 2.4),
]

CLOCK_PHASE_DURATIONS = dict(CLOCK_PHASES)
CLOCK_PHASE_NAMES = [name for name, _ in CLOCK_PHASES]

# Act II Pixel-Art Letter Stanzas (Lady's Note style)
LETTER_DROP_CAP = "A"
LETTER_STANZAS = [
    (
        "body",
        "fter the eclipse tore away all that we were, nothing remained of the "
        "knight save a single trembling hand. Ashamed and broken, we fled the "
        "ruin and hid beneath the eaves of a quiet guildhouse.",
    ),
    ("divider", ""),
    (
        "body",
        "Yet shadows keep no secrets for long. Before the third night fell, "
        "the Lady of the house caught us hiding among her rafters—and offered "
        "neither pity nor shelter for free. \"No squatters beneath my roof,\" "
        "she declared. \"Hand or no hand, you will work for your keep and pay "
        "what you owe.\"",
    ),
    ("divider", ""),
    (
        "body",
        "Outside her door, the clearing crawls with slimes and stray coin. "
        "A humbling lot for what was once steel and glory...",
    ),
    ("emphasis", "But so be it."),
]


# ---------------------------------------------------------------------------
# Pure Kinematics & Pixel-Letter Layout Helpers (Decoupled for Unit Testing)
# ---------------------------------------------------------------------------

def clamp01(value):
    return max(0.0, min(1.0, float(value)))


def ease_in_out_cubic(t):
    t = clamp01(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) * 0.5


def ease_out_cubic(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_heavy_wheel(t):
    """Slow, weighty mechanical wheel turn with subtle heavy gear settle at the end."""
    t = clamp01(t)
    # Slow acceleration out of stillness, deliberate heavy crawl, firm mechanical lock
    s = ease_in_out_cubic(t)
    # Tiny micro-cog resistance ripple while turning
    cog = math.sin(t * math.pi * 6.0) * 0.008 * math.sin(t * math.pi)
    return clamp01(s + cog)


def compute_turning_clock_state(phase_name, progress):
    """Compute wheel rotation angle (deg CCW), active hour index (0=12, 1=3, 2=6, 3=9),
    eclipse warp strength [0..1], and zenith spotlight glow [0..1] for a stationary camera."""
    p = clamp01(progress)

    if phase_name == "CLOCK_FADE_IN":
        e = ease_out_cubic(p)
        return {
            "wheel_deg": 0.0,
            "active_hour": 0,
            "turning": False,
            "warp": 0.0,
            "spotlight": 0.30 + 0.55 * e,
        }

    if phase_name == "HOUR_12_SUN":
        return {
            "wheel_deg": 0.0,
            "active_hour": 0,
            "turning": False,
            "warp": 0.0,
            "spotlight": 0.85 + 0.15 * math.sin(p * math.pi),
        }

    if phase_name == "TURN_12_TO_3":
        e = ease_heavy_wheel(p)
        return {
            "wheel_deg": 90.0 * e,
            "active_hour": 0 if p < 0.52 else 1,
            "turning": True,
            "warp": math.sin(p * math.pi) ** 0.85,
            "spotlight": 0.55 + 0.35 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_3_ECLIPSE":
        return {
            "wheel_deg": 90.0,
            "active_hour": 1,
            "turning": False,
            "warp": max(0.0, 0.35 * (1.0 - p * 1.4)),
            "spotlight": 0.90 + 0.10 * math.sin(p * math.tau * 1.2),
        }

    if phase_name == "TURN_3_TO_6":
        e = ease_heavy_wheel(p)
        return {
            "wheel_deg": 90.0 + 90.0 * e,
            "active_hour": 1 if p < 0.5 else 2,
            "turning": True,
            "warp": 0.0,
            "spotlight": 0.55 + 0.30 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_6_HAND":
        return {
            "wheel_deg": 180.0,
            "active_hour": 2,
            "turning": False,
            "warp": 0.0,
            "spotlight": 0.86 + 0.14 * math.sin(p * math.pi),
        }

    if phase_name == "TURN_6_TO_9":
        e = ease_heavy_wheel(p)
        return {
            "wheel_deg": 180.0 + 90.0 * e,
            "active_hour": 2 if p < 0.5 else 3,
            "turning": True,
            "warp": 0.0,
            "spotlight": 0.55 + 0.30 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_9_TREE":
        return {
            "wheel_deg": 270.0,
            "active_hour": 3,
            "turning": False,
            "warp": 0.0,
            "spotlight": 0.88 + 0.12 * math.sin(p * math.pi),
        }

    # CLOCK_TO_LETTER: wheel rests at IX Tree as darkness softly closes before the pixel letter
    return {
        "wheel_deg": 270.0,
        "active_hour": 3,
        "turning": False,
        "warp": 0.0,
        "spotlight": max(0.0, 0.88 * (1.0 - ease_in_out_cubic(p))),
    }


def layout_dropcap_paragraphs(
    stanzas,
    measure_fn,
    full_width,
    indent_x,
    dropcap_lines=3,
    line_height=34,
    stanza_gap=16,
    divider_height=24,
):
    """Wrap pixel-letter stanzas so opening lines indent neatly beside the pixel drop-cap,
    then flow across the full parchment width."""
    items = []
    cur_y = 0
    char_cursor = 0
    body_line_count = 0

    for idx, (kind, raw_text) in enumerate(stanzas):
        if kind == "divider":
            items.append({
                "kind": "divider",
                "x": 0,
                "y": cur_y + divider_height // 2,
                "text": "",
                "char_start": char_cursor,
                "char_end": char_cursor,
            })
            cur_y += divider_height
            continue

        if kind == "emphasis":
            cur_y += 26
            items.append({
                "kind": "emphasis",
                "x": 0,
                "y": cur_y,
                "text": raw_text,
                "char_start": char_cursor,
                "char_end": char_cursor + len(raw_text),
            })
            char_cursor += len(raw_text)
            cur_y += line_height + 6
            continue

        words = raw_text.split(" ")
        cur_line = ""
        first_para = (idx == 0)

        for word in words:
            use_indent = first_para and body_line_count < dropcap_lines
            max_w = (full_width - indent_x) if use_indent else full_width
            candidate = f"{cur_line} {word}".strip() if cur_line else word
            if measure_fn(candidate) <= max_w or not cur_line:
                cur_line = candidate
            else:
                x_off = indent_x if use_indent else 0
                items.append({
                    "kind": "text",
                    "x": x_off,
                    "y": cur_y,
                    "text": cur_line,
                    "char_start": char_cursor,
                    "char_end": char_cursor + len(cur_line),
                })
                char_cursor += len(cur_line) + 1
                cur_y += line_height
                body_line_count += 1
                cur_line = word

        if cur_line:
            use_indent = first_para and body_line_count < dropcap_lines
            x_off = indent_x if use_indent else 0
            items.append({
                "kind": "text",
                "x": x_off,
                "y": cur_y,
                "text": cur_line,
                "char_start": char_cursor,
                "char_end": char_cursor + len(cur_line),
            })
            char_cursor += len(cur_line) + 1
            cur_y += line_height
            body_line_count += 1

        if idx + 1 < len(stanzas) and stanzas[idx + 1][0] != "divider":
            cur_y += stanza_gap

    return items, char_cursor, cur_y


# ---------------------------------------------------------------------------
# PrologueCutscene Controller
# ---------------------------------------------------------------------------

class PrologueCutscene:
    """Two-act dark-fantasy prologue:
    Act I  — Stationary camera, slow turning Fear & Hunger skin-and-bone clock (12->3->6->9).
    Act II — Fullscreen Lady's-note style pixel parchment with slow pixel-ink writing."""

    def __init__(self, headless=False):
        self.headless = headless
        self.time = 0.0
        self.state = "CLOCK_FADE_IN"
        self.state_timer = 0.0

        self.fade_alpha = 255.0
        self.flash_alpha = 0.0
        self.flash_color = EMBER_GOLD
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._tick_accum = 0.0

        # Act II pixel letter state
        self.shown_chars = 0.0
        self.letter_write_speed = 23.0  # Slow, contemplative medieval writing
        self.letter_total_chars = 1
        self.letter_items = []
        self._last_quill_char = 0
        self.letter_slide_t = 0.0

        self.skip_rect = pygame.Rect(WIDTH - 134, 16, 118, 32) if pygame is not None else None
        self.skip_hovered = False
        self._prev_skip_hovered = False

        # Sparse drifting ash/ember motes matching Fear & Hunger dread atmosphere
        rng = random.Random(6661)
        self.motes = [
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "vx": rng.uniform(-7.0, 7.0),
                "vy": rng.uniform(10.0, 26.0),
                "size": rng.choice([2, 2, 3, 4]),
                "phase": rng.uniform(0.0, math.tau),
            }
            for _ in range(36)
        ]

        self.clock_wheel = None
        self.bone_pointer = None
        self.parchment_surf = None
        self.glow_ember = None
        self.glow_bruise = None
        self.eclipse_shadow = None
        self.vignette = None

        self.header_font = None
        self.dropcap_font = None
        self.body_font = None
        self.emphasis_font = None
        self.small_font = None

        self._build_letter_layout()

        if not headless and pygame is not None:
            self._load_assets()
            self._build_letter_layout()

    def _load_assets(self):
        self.clock_wheel = pygame.image.load(
            os.path.join(ASSETS_DIR, "prologue_flesh_clock.png")
        ).convert_alpha()
        self.bone_pointer = pygame.image.load(
            os.path.join(ASSETS_DIR, "prologue_bone_pointer.png")
        ).convert_alpha()
        self.parchment_surf = pygame.image.load(
            os.path.join(ASSETS_DIR, "prologue_letter_parchment.png")
        ).convert_alpha()

        self.glow_ember = self._build_radial_glow(380, (218, 148, 72), max_alpha=68)
        self.glow_bruise = self._build_radial_glow(420, (142, 42, 34), max_alpha=76)
        self.eclipse_shadow = self._build_radial_glow(460, (8, 5, 7), max_alpha=220)
        self.vignette = self._build_vignette()

        # Exact pixel fonts matching Lady's pre-battle note (src/intro.py)
        self.header_font = get_font(22, bold=True)
        self.dropcap_font = get_font(42, bold=True)
        self.body_font = get_font(21, bold=False)
        self.emphasis_font = get_font(25, bold=True)
        self.small_font = get_font(13, bold=True)

    def _build_letter_layout(self):
        # Parchment sprite is 1216x672 centered on 1280x720 -> top-left at (32, 24)
        self.parch_x = (WIDTH - 1216) // 2
        self.parch_y = (HEIGHT - 672) // 2
        self.letter_origin_x = self.parch_x + 92
        self.letter_origin_y = self.parch_y + 148
        self.letter_width = 1032
        self.dropcap_size = 64
        self.dropcap_gap = 16

        if self.body_font is not None:
            measure = lambda s: self.body_font.size(s)[0]
        else:
            measure = lambda s: len(s) * 12

        self.letter_items, self.letter_total_chars, self.letter_total_h = layout_dropcap_paragraphs(
            LETTER_STANZAS,
            measure_fn=measure,
            full_width=self.letter_width,
            indent_x=self.dropcap_size + self.dropcap_gap,
            dropcap_lines=2,
            line_height=36,
            stanza_gap=18,
            divider_height=30,
        )

    def _build_radial_glow(self, size, rgb, max_alpha=64):
        sz = 64
        surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c = sz * 0.5
        for y in range(sz):
            for x in range(sz):
                d = math.hypot(x - c, y - c) / c
                if d < 1.0:
                    a = int(((1.0 - d) ** 2.1) * max_alpha)
                    surf.set_at((x, y), (*rgb, a))
        return pygame.transform.smoothscale(surf, (size, size))

    def _build_vignette(self):
        vw, vh = 160, 90
        surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
        cx, cy = vw * 0.5, vh * 0.44
        for y in range(vh):
            for x in range(vw):
                d = math.hypot((x - cx) / (vw * 0.52), (y - cy) / (vh * 0.56))
                if d > 0.36:
                    a = min(230, int(((d - 0.36) / 0.72) ** 1.55 * 230))
                    surf.set_at((x, y), (8, 5, 7, a))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))

    def start(self):
        self.time = 0.0
        self.state = "CLOCK_FADE_IN"
        self.state_timer = 0.0
        self.fade_alpha = 255.0
        self.flash_alpha = 0.0
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._tick_accum = 0.0

        self.shown_chars = 0.0
        self._last_quill_char = 0
        self.letter_slide_t = 0.0
        self.skip_hovered = False
        self._prev_skip_hovered = False

        audio.set_bgm_duck(0.82)
        audio.play_bgm("gameover", fade_sec=1.6)
        audio.play("timer_tick", volume_scale=0.50)

    def _enter_clock_phase(self, phase_name):
        self.state = phase_name
        self.state_timer = 0.0
        self._tick_accum = 0.0

        if phase_name == "HOUR_12_SUN":
            audio.play("dawn_chime", volume_scale=0.62)
        elif phase_name == "TURN_12_TO_3":
            audio.play("timer_tick", volume_scale=0.72)
        elif phase_name == "HOUR_3_ECLIPSE":
            self.flash_color = (168, 48, 34)
            self.flash_alpha = 140.0
            self.shake_strength = 8.0
            self.shake_timer = 0.52
            audio.play("day_end_bell", volume_scale=0.92)
            audio.play("bill_failed", volume_scale=0.55)
        elif phase_name == "TURN_3_TO_6":
            audio.play("timer_tick", volume_scale=0.68)
        elif phase_name == "HOUR_6_HAND":
            self.flash_color = (146, 104, 68)
            self.flash_alpha = 55.0
            audio.play("timer_urgent", volume_scale=0.48)
        elif phase_name == "TURN_6_TO_9":
            audio.play("timer_tick", volume_scale=0.64)
        elif phase_name == "HOUR_9_TREE":
            self.flash_color = EMBER_GOLD
            self.flash_alpha = 80.0
            audio.play("dawn_chime", volume_scale=0.76)
            audio.play("upgrade_keystone", volume_scale=0.40)
        elif phase_name == "CLOCK_TO_LETTER":
            audio.play("paper_slide", volume_scale=0.58)

    def _enter_letter_act(self):
        self.state = "LETTER_FADE_IN"
        self.state_timer = 0.0
        self.fade_alpha = 255.0
        self.letter_slide_t = 0.0
        self.shown_chars = 0.0
        self._last_quill_char = 0
        audio.play("page_flip", volume_scale=0.74)
        audio.set_bgm_duck(0.66)
        audio.play_bgm("guild", fade_sec=1.5)

    def request_skip(self):
        if self.state == "FADE_TO_GAME":
            return
        self.state = "FADE_TO_GAME"
        self.state_timer = 0.0
        audio.play_confirm()
        audio.stop_bgm(fade_sec=0.45)

    def advance(self):
        if self.state in CLOCK_PHASE_DURATIONS:
            idx = CLOCK_PHASE_NAMES.index(self.state)
            self.fade_alpha = 0.0
            if idx + 1 < len(CLOCK_PHASE_NAMES):
                self._enter_clock_phase(CLOCK_PHASE_NAMES[idx + 1])
            else:
                self._enter_letter_act()
            return "CLICK"

        if self.state == "LETTER_FADE_IN":
            self.fade_alpha = 0.0
            self.letter_slide_t = 1.0
            self.state = "LETTER_WRITING"
            self.state_timer = 0.0
            return "CLICK"

        if self.state == "LETTER_WRITING":
            self.shown_chars = float(self.letter_total_chars)
            self.state = "LETTER_READY"
            self.state_timer = 0.0
            audio.play("paper_grip", volume_scale=0.72)
            return "CLICK"

        if self.state == "LETTER_READY":
            self.state = "FADE_TO_GAME"
            self.state_timer = 0.0
            audio.play("paper_dismiss", volume_scale=0.76)
            audio.stop_bgm(fade_sec=0.55)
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
            self.flash_alpha = max(0.0, self.flash_alpha - dt_c * 240.0)
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt_c)

        upward_boost = 1.35 if self.state in ("HOUR_6_HAND", "HOUR_9_TREE") else 1.0
        for m in self.motes:
            m["y"] -= m["vy"] * upward_boost * dt_c
            m["x"] += (m["vx"] + math.sin(self.time * 1.1 + m["phase"]) * 6.0) * dt_c
            if m["y"] < -10:
                m["y"] = HEIGHT + 10
                m["x"] = (m["x"] + 109.0) % WIDTH

        if mouse_pos is not None and self.skip_rect is not None and self.state != "FADE_TO_GAME":
            self.skip_hovered = self.skip_rect.collidepoint(mouse_pos)
            if self.skip_hovered and not self._prev_skip_hovered:
                audio.play_hover()
            self._prev_skip_hovered = self.skip_hovered
        else:
            self.skip_hovered = False
            self._prev_skip_hovered = False

        # --- Act I: Stationary Camera, Slow Turning Skin-Horror Clock ---
        if self.state in CLOCK_PHASE_DURATIONS:
            dur = CLOCK_PHASE_DURATIONS[self.state]
            progress = clamp01(self.state_timer / dur)

            if self.state == "CLOCK_FADE_IN":
                self.fade_alpha = 255.0 * (1.0 - ease_out_cubic(progress))
                self._tick_accum += dt_c
                if self._tick_accum >= 1.1:
                    self._tick_accum -= 1.1
                    audio.play("timer_tick", volume_scale=0.35)
            elif self.state == "CLOCK_TO_LETTER":
                self.fade_alpha = 255.0 * ease_in_out_cubic(progress)
            else:
                self.fade_alpha = 0.0

            # Slow, heavy mechanical cog clicks while the giant flesh wheel grinds
            if self.state in ("TURN_12_TO_3", "TURN_3_TO_6", "TURN_6_TO_9"):
                self._tick_accum += dt_c
                if self._tick_accum >= 0.68 and progress < 0.90:
                    self._tick_accum -= 0.68
                    audio.play("timer_tick", volume_scale=0.48)

            if self.state_timer >= dur:
                idx = CLOCK_PHASE_NAMES.index(self.state)
                if idx + 1 < len(CLOCK_PHASE_NAMES):
                    self._enter_clock_phase(CLOCK_PHASE_NAMES[idx + 1])
                else:
                    self._enter_letter_act()

        # --- Act II: Fullscreen Pixel-Art Parchment Letter (Lady's Note Style) ---
        elif self.state == "LETTER_FADE_IN":
            self.fade_alpha = max(0.0, self.fade_alpha - dt_c * 220.0)
            self.letter_slide_t = min(1.0, self.letter_slide_t + dt_c * 1.45)
            if self.fade_alpha <= 0.0 and self.letter_slide_t >= 1.0:
                self.state = "LETTER_WRITING"
                self.state_timer = 0.0

        elif self.state == "LETTER_WRITING":
            self.fade_alpha = 0.0
            self.letter_slide_t = 1.0
            self.shown_chars = min(
                float(self.letter_total_chars),
                self.shown_chars + self.letter_write_speed * dt_c,
            )
            cur_int = int(self.shown_chars)
            if cur_int - self._last_quill_char >= 24:
                self._last_quill_char = cur_int
                audio.play("ui_hover", volume_scale=0.22, cooldown_override=0.24)

            if self.shown_chars >= self.letter_total_chars:
                self.state = "LETTER_READY"
                self.state_timer = 0.0
                audio.play("paper_grip", volume_scale=0.72)

        elif self.state == "LETTER_READY":
            self.fade_alpha = 0.0

        elif self.state == "FADE_TO_GAME":
            self.fade_alpha = min(255.0, self.fade_alpha + dt_c * 300.0)
            if self.fade_alpha >= 255.0:
                audio.set_bgm_duck(1.0)
                return "DONE"

        return None

    # -----------------------------------------------------------------------
    # Rendering — Act I: Stationary Camera, Turning Skin-Horror Clock
    # -----------------------------------------------------------------------

    def _current_clock_state(self):
        if self.state in CLOCK_PHASE_DURATIONS:
            dur = CLOCK_PHASE_DURATIONS[self.state]
            return compute_turning_clock_state(self.state, self.state_timer / dur)
        return compute_turning_clock_state("CLOCK_TO_LETTER", 1.0)

    def _draw_clock_act(self, screen):
        st = self._current_clock_state()
        screen.fill(INK_BG)

        # Stationary camera micro-shake ONLY on Eclipse impact toll or subtle cog grind
        ox, oy = 0, 0
        if self.shake_timer > 0.0:
            amp = self.shake_strength * (self.shake_timer / 0.52)
            ox = int(math.sin(self.time * 58.0) * amp)
            oy = int(math.cos(self.time * 50.0) * amp * 0.7)

        # Soft ominous aura behind the stationary top zenith medallion position
        spot = st["spotlight"]
        if spot > 0.02:
            pulse = 0.94 + math.sin(self.time * 2.4) * 0.06
            glow_src = self.glow_bruise if st["active_hour"] == 1 else self.glow_ember
            gs = pygame.transform.smoothscale(
                glow_src,
                (int(390 * pulse), int(390 * pulse)),
            )
            gs.set_alpha(int(255 * spot))
            screen.blit(gs, gs.get_rect(center=(WHEEL_CENTER_X + ox, ZENITH_MEDALLION_Y + oy)))

        # Rotate the monstrous pixel-art skin-and-bone wheel around its STATIONARY center
        # (pygame.transform.rotate keeps crisp nearest-neighbor Fear & Hunger pixels!)
        rot_wheel = pygame.transform.rotate(self.clock_wheel, st["wheel_deg"])
        w_rect = rot_wheel.get_rect(center=(WHEEL_CENTER_X + ox, WHEEL_CENTER_Y + oy))
        screen.blit(rot_wheel, w_rect)

        # Soft abyssal eclipse shadow sweep while turning 12 (Sun) -> 3 (Eclipse)
        warp = st["warp"]
        if warp > 0.02:
            dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            dark.fill((8, 5, 7, int(min(135, warp * 120))))
            screen.blit(dark, (0, 0))

            sweep_x = int(WHEEL_CENTER_X + (0.5 - warp) * 240)
            sweep_y = int(ZENITH_MEDALLION_Y + 12)
            emb_sz = int(340 + 180 * warp)
            emb = pygame.transform.smoothscale(self.glow_bruise, (emb_sz, emb_sz))
            emb.set_alpha(int(min(220, warp * 205)))
            screen.blit(emb, emb.get_rect(center=(sweep_x, sweep_y)))

            sh_sz = int(280 + 160 * warp)
            sh = pygame.transform.smoothscale(self.eclipse_shadow, (sh_sz, sh_sz))
            sh.set_alpha(int(min(230, warp * 215)))
            screen.blit(sh, sh.get_rect(center=(sweep_x, sweep_y)))

        # Stationary carved bone zenith pointer at top center (ticks slightly when wheel turns)
        ptr_tick = int(math.sin(self.time * 14.0) * 2.0) if st["turning"] else 0
        ptr_rect = self.bone_pointer.get_rect(midtop=(WHEEL_CENTER_X + ox, POINTER_TOP_Y + ptr_tick + oy))
        screen.blit(self.bone_pointer, ptr_rect)

        # Drifting dark-fantasy ash / ember motes
        mote_base = (196, 98, 62) if st["active_hour"] == 1 else (216, 186, 134)
        for m in self.motes:
            tw = 0.55 + 0.45 * math.sin(self.time * 2.2 + m["phase"])
            col = (
                max(0, min(255, int(mote_base[0] * tw))),
                max(0, min(255, int(mote_base[1] * tw))),
                max(0, min(255, int(mote_base[2] * tw))),
            )
            pygame.draw.rect(screen, col, (int(m["x"]), int(m["y"]), m["size"], m["size"]))

        screen.blit(self.vignette, (0, 0))

        if self.flash_alpha > 2.0:
            fl = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fl.fill((*self.flash_color, int(min(255.0, self.flash_alpha))))
            screen.blit(fl, (0, 0))

    # -----------------------------------------------------------------------
    # Rendering — Act II: Fullscreen Pixel-Art Letter (Lady's Note Style)
    # -----------------------------------------------------------------------

    def _draw_pixel_dropcap(self, screen, x, y, size):
        """Crisp pixel-art illuminated initial box matching Lady's note parchment palette."""
        # Outer dark ink pixel frame & crimson wax fill
        pygame.draw.rect(screen, (32, 22, 16), (x, y, size, size))
        pygame.draw.rect(screen, (148, 36, 28), (x + 4, y + 4, size - 8, size - 8))
        pygame.draw.rect(screen, (212, 190, 150), (x + 8, y + 8, size - 16, size - 16), width=2)
        # Pixel corner dots
        for cx, cy in ((x + 12, y + 12), (x + size - 16, y + 12), (x + 12, y + size - 16), (x + size - 16, y + size - 16)):
            pygame.draw.rect(screen, (244, 232, 202), (cx, cy, 4, 4))

        sh = self.dropcap_font.render(LETTER_DROP_CAP, True, (58, 16, 14))
        ch = self.dropcap_font.render(LETTER_DROP_CAP, True, (248, 238, 212))
        tx = x + (size - ch.get_width()) // 2
        ty = y + (size - ch.get_height()) // 2 + 2
        screen.blit(sh, (tx + 2, ty + 2))
        screen.blit(ch, (tx, ty))

    def _draw_letter_act(self, screen):
        # Dark vintage wooden table desk backdrop behind the deckled parchment edges
        screen.fill((16, 11, 10))

        eased = ease_out_cubic(self.letter_slide_t)
        offset_y = int((1.0 - eased) * 28.0)
        sway_y = int(math.sin(self.time * 1.6) * 1.5) if self.state == "LETTER_READY" else 0
        px = self.parch_x
        py = self.parch_y + offset_y + sway_y

        # Subtle drop shadow beneath the deckled pixel parchment
        shad = pygame.Surface((1228, 684), pygame.SRCALPHA)
        pygame.draw.rect(shad, (6, 4, 5, 165), (0, 0, 1228, 684), border_radius=4)
        screen.blit(shad, (px + 4, py + 6))

        # Fullscreen 4x pixel-art folded parchment (matching Lady's note)
        screen.blit(self.parchment_surf, (px, py))

        # Formal vintage deed header (matching Lady's note top styling!)
        tag = self.small_font.render("CHRONICLE  -  AFTER THE ECLIPSE", True, NOTE_INK_SOFT)
        screen.blit(tag, (px + 206, py + 58))

        title = self.header_font.render("A REMNANT'S ACCOUNT", True, NOTE_INK_DARK)
        screen.blit(title, (px + (1216 - title.get_width()) // 2, py + 88))
        pygame.draw.line(screen, NOTE_RULE_COL, (px + 86, py + 128), (px + 1216 - 86, py + 128), 2)

        ox = self.letter_origin_x
        oy = self.letter_origin_y + offset_y + sway_y

        # Pixel illuminated drop-cap 'A'
        self._draw_pixel_dropcap(screen, ox, oy + 4, self.dropcap_size)

        # Slow pixel-font writing reveal
        shown = self.shown_chars
        for item in self.letter_items:
            kind = item["kind"]
            iy = oy + item["y"]

            if kind == "divider":
                if shown >= item["char_start"] and item["char_start"] > 0:
                    mid_x = ox + self.letter_width // 2
                    pygame.draw.line(screen, NOTE_RULE_COL, (mid_x - 140, iy), (mid_x - 16, iy), 2)
                    pygame.draw.line(screen, NOTE_RULE_COL, (mid_x + 16, iy), (mid_x + 140, iy), 2)
                    # Crisp pixel diamond ornament
                    pygame.draw.rect(screen, NOTE_INK_SOFT, (mid_x - 4, iy - 4, 8, 8))
                    pygame.draw.rect(screen, (232, 214, 178), (mid_x - 2, iy - 2, 4, 4))
                continue

            if shown <= item["char_start"]:
                continue

            font = self.emphasis_font if kind == "emphasis" else self.body_font
            ink_col = NOTE_INK_CRIMSON if kind == "emphasis" else NOTE_INK_MID
            text = item["text"]
            local_shown = min(float(len(text)), shown - item["char_start"])
            vis_count = int(local_shown)

            lx = ox + item["x"]
            if vis_count > 0:
                surf = font.render(text[:vis_count], True, ink_col)
                screen.blit(surf, (lx, iy))

            # Subtle fading newest ink character
            if vis_count < len(text) and local_shown - vis_count > 0.05:
                ch_surf = font.render(text[vis_count], True, ink_col)
                ch_surf.set_alpha(int(65 + 190 * (local_shown - vis_count)))
                cx = lx + (font.size(text[:vis_count])[0] if vis_count > 0 else 0)
                screen.blit(ch_surf, (cx, iy))

        # Bottom-right prompt tucked cleanly beside the pixel red wax seal
        if self.state == "LETTER_READY":
            pulse = 165 + int(math.sin(self.time * 4.2) * 75)
            prompt = self.small_font.render("[ CLICK / SPACE TO BEGIN ]", True, NOTE_INK_MID)
            prompt.set_alpha(max(75, min(255, pulse)))
            screen.blit(prompt, (px + 1216 - 196 - prompt.get_width(), py + 672 - 110))

    # -----------------------------------------------------------------------
    # Shared Skip Badge & Master Draw
    # -----------------------------------------------------------------------

    def _draw_skip_button(self, screen):
        if self.state == "FADE_TO_GAME":
            return
        rect = self.skip_rect
        is_letter = self.state in ("LETTER_FADE_IN", "LETTER_WRITING", "LETTER_READY")

        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        if is_letter:
            bg = (58, 36, 22, 225) if self.skip_hovered else (36, 22, 14, 195)
            border = (216, 196, 154) if self.skip_hovered else (158, 126, 86)
            txt_col = (248, 238, 212) if self.skip_hovered else (232, 214, 178)
        else:
            bg = (42, 16, 26, 215) if self.skip_hovered else (16, 10, 12, 145)
            border = EMBER_GOLD if self.skip_hovered else (118, 96, 78)
            txt_col = (242, 230, 198) if self.skip_hovered else (184, 154, 112)

        pygame.draw.rect(surf, bg, (0, 0, rect.w, rect.h), border_radius=4)
        screen.blit(surf, rect.topleft)
        pygame.draw.rect(screen, border, rect, width=1 if not self.skip_hovered else 2, border_radius=4)

        lbl = self.small_font.render("SKIP  [ESC]", True, txt_col)
        screen.blit(lbl, (rect.centerx - lbl.get_width() // 2, rect.centery - lbl.get_height() // 2 + 1))

    def draw(self, screen):
        if pygame is None:
            return

        if self.state in CLOCK_PHASE_DURATIONS:
            self._draw_clock_act(screen)
        elif self.state in ("LETTER_FADE_IN", "LETTER_WRITING", "LETTER_READY"):
            self._draw_letter_act(screen)
        elif self.state == "FADE_TO_GAME":
            if self.shown_chars > 0.0 or self.letter_slide_t > 0.0:
                self._draw_letter_act(screen)
            else:
                self._draw_clock_act(screen)

        self._draw_skip_button(screen)

        if self.fade_alpha > 1.0:
            fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fade.fill((*INK_BG, int(min(255.0, self.fade_alpha))))
            screen.blit(fade, (0, 0))
