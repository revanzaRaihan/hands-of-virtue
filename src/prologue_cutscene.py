"""Prologue origin cutscene: Obsidian-and-gold clockwork sequence (12 -> 3 -> 6 -> 9)
followed by a fullscreen illuminated medieval parchment letter."""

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
# Pure Constants & Clock Geometry (Normalized to Clock Dial Diameter = 1.0)
# ---------------------------------------------------------------------------

OBSIDIAN_BG = (8, 7, 11)
GOLD_BRIGHT = (247, 215, 116)
GOLD_MID = (201, 151, 59)
GOLD_BRONZE = (122, 85, 32)
ECLIPSE_EMBER = (184, 59, 40)

PARCHMENT_INK = (38, 24, 15)
PARCHMENT_INK_MUTED = (106, 74, 46)
PARCHMENT_CRIMSON = (132, 36, 28)

# Matches the exact geometry baked into assets/prologue_clock_dial.png (2400px master)
DIAL_BASE_DIAMETER = 640.0
MEDALLION_ORBIT_NORM = 610.0 / 2400.0   # 0.254167 of dial diameter
MEDALLION_DIAM_NORM = 516.0 / 2400.0    # 0.215 of dial diameter

CLOCK_HOURS = [
    {
        "id": "sun",
        "hour": 12,
        "angle_deg": 0.0,
        "pos": (0.0, -MEDALLION_ORBIT_NORM),
        "image": "prologue_medallion_sun.png",
        "glow_rgb": (250, 214, 114),
        "mote_rgb": (250, 220, 130),
    },
    {
        "id": "eclipse",
        "hour": 3,
        "angle_deg": 90.0,
        "pos": (MEDALLION_ORBIT_NORM, 0.0),
        "image": "prologue_medallion_eclipse.png",
        "glow_rgb": (212, 92, 46),
        "mote_rgb": (216, 118, 62),
    },
    {
        "id": "hand",
        "hour": 6,
        "angle_deg": 180.0,
        "pos": (0.0, MEDALLION_ORBIT_NORM),
        "image": "prologue_medallion_hand.png",
        "glow_rgb": (232, 186, 94),
        "mote_rgb": (244, 206, 114),
    },
    {
        "id": "tree",
        "hour": 9,
        "angle_deg": 270.0,
        "pos": (-MEDALLION_ORBIT_NORM, 0.0),
        "image": "prologue_medallion_tree.png",
        "glow_rgb": (246, 212, 118),
        "mote_rgb": (252, 224, 134),
    },
]

CLOCK_ASSETS = [
    "prologue_clock_dial.png",
    "prologue_medallion_sun.png",
    "prologue_medallion_eclipse.png",
    "prologue_medallion_hand.png",
    "prologue_medallion_tree.png",
    "prologue_parchment.png",
]

# Ordered Act I timeline (pure visuals + sound, zero text)
CLOCK_PHASES = [
    ("CLOCK_FADE_IN", 2.0),
    ("HOUR_12_SUN", 3.1),
    ("WARP_12_TO_3", 2.1),
    ("HOUR_3_ECLIPSE", 3.1),
    ("SWEEP_3_TO_6", 1.55),
    ("HOUR_6_HAND", 3.1),
    ("SWEEP_6_TO_9", 1.55),
    ("HOUR_9_TREE", 3.1),
    ("CLOCK_TO_LETTER", 1.85),
]

CLOCK_PHASE_DURATIONS = dict(CLOCK_PHASES)
CLOCK_PHASE_NAMES = [name for name, _ in CLOCK_PHASES]

# Act II Illuminated Medieval Letter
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
# Pure Math & Layout Helpers (Decoupled for Deterministic Unit Testing)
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


def ease_out_back_subtle(t, overshoot=0.9):
    """Smooth settle with subtle mechanical clock-hand lock overshoot."""
    t = clamp01(t)
    c1 = overshoot
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def compute_clock_state(phase_name, progress):
    """Compute clock hand angle (deg), virtual camera (x, y, zoom), active hour index,
    and eclipse warp intensity [0..1] for any Act I phase and normalized progress [0..1]."""
    p = clamp01(progress)
    h12 = CLOCK_HOURS[0]["pos"]
    h3 = CLOCK_HOURS[1]["pos"]
    h6 = CLOCK_HOURS[2]["pos"]
    h9 = CLOCK_HOURS[3]["pos"]

    zoom_focus = 2.24

    if phase_name == "CLOCK_FADE_IN":
        e = ease_out_cubic(p)
        return {
            "hand_deg": 0.0,
            "cam_x": 0.0,
            "cam_y": 0.0,
            "zoom": 0.96 + 0.08 * e,
            "active_hour": -1,
            "warp": 0.0,
            "glow_strength": 0.25 * e,
        }

    if phase_name == "HOUR_12_SUN":
        # Glide cleanly from full clock into XII Sun medallion during first 45% of phase
        g = ease_in_out_cubic(min(1.0, p / 0.45))
        drift = math.sin(p * math.pi) * 0.05
        return {
            "hand_deg": 0.0,
            "cam_x": h12[0] * g,
            "cam_y": h12[1] * g,
            "zoom": 1.04 + (zoom_focus - 1.04) * g + drift,
            "active_hour": 0,
            "warp": 0.0,
            "glow_strength": 0.45 + 0.55 * g,
        }

    if phase_name == "WARP_12_TO_3":
        # Dramatic clockwise sweep 0 -> 90 deg with dip-out arc and eclipse shadow warp
        e_cam = ease_in_out_cubic(p)
        e_hand = ease_out_back_subtle(p, overshoot=0.65)
        hand_deg = 90.0 * e_hand
        # Mid-arc pullback lets the player see the clock sweeping across the quadrant
        arc_dip = math.sin(p * math.pi)
        cam_x = h12[0] + (h3[0] - h12[0]) * e_cam
        cam_y = h12[1] + (h3[1] - h12[1]) * e_cam
        zoom = zoom_focus - 0.68 * arc_dip
        warp = math.sin(p * math.pi) ** 0.85
        return {
            "hand_deg": hand_deg,
            "cam_x": cam_x,
            "cam_y": cam_y,
            "zoom": zoom,
            "active_hour": 0 if p < 0.52 else 1,
            "warp": warp,
            "glow_strength": 0.55 + 0.45 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_3_ECLIPSE":
        drift = math.sin(p * math.pi) * 0.06
        return {
            "hand_deg": 90.0,
            "cam_x": h3[0],
            "cam_y": h3[1],
            "zoom": zoom_focus + drift,
            "active_hour": 1,
            "warp": max(0.0, 0.35 * (1.0 - p * 1.4)),
            "glow_strength": 0.90 + 0.10 * math.sin(p * math.tau * 1.5),
        }

    if phase_name == "SWEEP_3_TO_6":
        e_cam = ease_in_out_cubic(p)
        e_hand = ease_out_back_subtle(p, overshoot=0.55)
        arc_dip = math.sin(p * math.pi)
        return {
            "hand_deg": 90.0 + 90.0 * e_hand,
            "cam_x": h3[0] + (h6[0] - h3[0]) * e_cam,
            "cam_y": h3[1] + (h6[1] - h3[1]) * e_cam,
            "zoom": zoom_focus - 0.66 * arc_dip,
            "active_hour": 1 if p < 0.5 else 2,
            "warp": 0.0,
            "glow_strength": 0.50 + 0.40 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_6_HAND":
        drift = math.sin(p * math.pi) * 0.05
        return {
            "hand_deg": 180.0,
            "cam_x": h6[0],
            "cam_y": h6[1],
            "zoom": zoom_focus + drift,
            "active_hour": 2,
            "warp": 0.0,
            "glow_strength": 0.85 + 0.15 * math.sin(p * math.pi),
        }

    if phase_name == "SWEEP_6_TO_9":
        e_cam = ease_in_out_cubic(p)
        e_hand = ease_out_back_subtle(p, overshoot=0.55)
        arc_dip = math.sin(p * math.pi)
        return {
            "hand_deg": 180.0 + 90.0 * e_hand,
            "cam_x": h6[0] + (h9[0] - h6[0]) * e_cam,
            "cam_y": h6[1] + (h9[1] - h6[1]) * e_cam,
            "zoom": zoom_focus - 0.66 * arc_dip,
            "active_hour": 2 if p < 0.5 else 3,
            "warp": 0.0,
            "glow_strength": 0.50 + 0.40 * abs(p - 0.5) * 2.0,
        }

    if phase_name == "HOUR_9_TREE":
        drift = math.sin(p * math.pi) * 0.06
        return {
            "hand_deg": 270.0,
            "cam_x": h9[0],
            "cam_y": h9[1],
            "zoom": zoom_focus + drift,
            "active_hour": 3,
            "warp": 0.0,
            "glow_strength": 0.88 + 0.12 * math.sin(p * math.pi),
        }

    # CLOCK_TO_LETTER: pull back gently from IX Tree toward full clock before golden dissolve
    e = ease_in_out_cubic(p)
    return {
        "hand_deg": 270.0,
        "cam_x": h9[0] * (1.0 - e),
        "cam_y": h9[1] * (1.0 - e),
        "zoom": zoom_focus + (1.06 - zoom_focus) * e,
        "active_hour": 3,
        "warp": 0.0,
        "glow_strength": max(0.2, 1.0 - 0.6 * e),
    }


def layout_dropcap_paragraphs(
    stanzas,
    measure_fn,
    full_width,
    indent_x,
    dropcap_lines=3,
    line_height=34,
    stanza_gap=18,
    divider_height=26,
):
    """Wrap medieval letter stanzas so the opening lines indent neatly beside the
    illuminated drop-cap, then flow across the full parchment writing field.

    Returns (items, total_chars, total_height) where each item is a dict:
      - kind: 'text' | 'emphasis' | 'divider'
      - x, y: pixel offsets relative to the writing block origin
      - text: line string
      - char_start, char_end: cumulative character indices for slow ink reveal
    """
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
            cur_y += 6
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

        # Body paragraph wrapping with drop-cap indentation on the first `dropcap_lines` lines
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

        # Add breathing space before next non-divider stanza
        if idx + 1 < len(stanzas) and stanzas[idx + 1][0] != "divider":
            cur_y += stanza_gap

    return items, char_cursor, cur_y


def _load_medieval_font(size, bold=False, italic=False, display=False):
    """Select an authentic serif/editorial font for the illuminated medieval letter."""
    if pygame is None:
        return None
    preferred = (
        ("notoserifdisplay", "georgia", "garamond", "palatinolinotype", "notoserif", "freeserif", "dejavuserif")
        if display
        else ("notoserif", "georgia", "garamond", "palatinolinotype", "freeserif", "liberationserif", "dejavuserif")
    )
    available = set(pygame.font.get_fonts())
    for name in preferred:
        if name in available:
            return pygame.font.SysFont(name, size, bold=bold, italic=italic)
    return get_font(size, bold=bold)


# ---------------------------------------------------------------------------
# PrologueCutscene Controller
# ---------------------------------------------------------------------------

class PrologueCutscene:
    """Two-act origin prologue:
    Act I  — Wordless obsidian-and-molten-gold clock sequence (12 Sun -> 3 Eclipse -> 6 Hand -> 9 Tree).
    Act II — Fullscreen illuminated medieval parchment letter with ornate drop-cap and slow ink reveal."""

    def __init__(self, headless=False):
        self.headless = headless
        self.time = 0.0
        self.state = "CLOCK_FADE_IN"
        self.state_timer = 0.0

        # Exposed fade alpha for main.py cursor visibility check
        self.fade_alpha = 255.0
        self.gold_veil_alpha = 0.0
        self.flash_alpha = 0.0
        self.flash_color = GOLD_BRIGHT
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._tick_accum = 0.0

        # Act II letter progress
        self.shown_chars = 0.0
        self.letter_write_speed = 26.0
        self.letter_total_chars = 1
        self.letter_items = []
        self._last_quill_char = 0
        self.seal_anim = 0.0
        self.seal_stamped = False

        # Skip button (quiet, unobtrusive top-right badge)
        self.skip_rect = pygame.Rect(WIDTH - 134, 16, 118, 32) if pygame is not None else None
        self.skip_hovered = False
        self._prev_skip_hovered = False

        # Atmospheric floating gold dust / ember motes
        rng = random.Random(12369)
        self.motes = [
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "vx": rng.uniform(-9.0, 9.0),
                "vy": rng.uniform(12.0, 34.0),
                "size": rng.choice([2, 2, 3, 4]),
                "phase": rng.uniform(0.0, math.tau),
            }
            for _ in range(42)
        ]

        # Graphics assets
        self.clock_dial = None
        self.medallions = {}
        self.parchment_bg = None
        self.glow_gold = None
        self.glow_ember = None
        self.eclipse_shadow = None
        self.vignette = None
        self.hand_icon_small = None

        self.dropcap_font = None
        self.letter_font = None
        self.emphasis_font = None
        self.prompt_font = None
        self.small_font = None

        # Precompute headless-safe letter layout (updated with real font metrics when graphics enabled)
        self._build_letter_layout()

        if not headless and pygame is not None:
            self._load_assets()
            self._build_letter_layout()

    def _load_assets(self):
        dial_path = os.path.join(ASSETS_DIR, "prologue_clock_dial.png")
        self.clock_dial = pygame.image.load(dial_path).convert_alpha()

        for hour in CLOCK_HOURS:
            mpath = os.path.join(ASSETS_DIR, hour["image"])
            self.medallions[hour["id"]] = pygame.image.load(mpath).convert_alpha()

        ppath = os.path.join(ASSETS_DIR, "prologue_parchment.png")
        parch = pygame.image.load(ppath).convert()
        if parch.get_size() != (WIDTH, HEIGHT):
            parch = pygame.transform.smoothscale(parch, (WIDTH, HEIGHT))
        self.parchment_bg = parch

        # Small open-hand silhouette for the crimson wax seal emblem
        hand_path = os.path.join(ASSETS_DIR, "hand_sprite.png")
        if os.path.exists(hand_path):
            hs = pygame.image.load(hand_path).convert_alpha()
            self.hand_icon_small = pygame.transform.smoothscale(hs, (24, 24))

        self.glow_gold = self._build_radial_glow(360, (248, 212, 112), max_alpha=68)
        self.glow_ember = self._build_radial_glow(360, (214, 82, 42), max_alpha=74)
        self.eclipse_shadow = self._build_radial_glow(420, (6, 4, 8), max_alpha=210)
        self.vignette = self._build_vignette()

        self.dropcap_font = _load_medieval_font(62, bold=True, display=True)
        self.letter_font = _load_medieval_font(22, bold=False, italic=False)
        self.emphasis_font = _load_medieval_font(25, bold=True, italic=True)
        self.prompt_font = _load_medieval_font(16, bold=False, italic=True)
        self.small_font = get_font(12, bold=True)

    def _build_letter_layout(self):
        # Inner parchment writing area inside assets/prologue_parchment.png borders
        self.letter_origin_x = 186
        self.letter_origin_y = 148
        self.letter_width = 908
        self.dropcap_size = 86
        self.dropcap_gap = 15

        if self.letter_font is not None:
            measure = lambda s: self.letter_font.size(s)[0]
        else:
            measure = lambda s: len(s) * 11

        self.letter_items, self.letter_total_chars, self.letter_total_h = layout_dropcap_paragraphs(
            LETTER_STANZAS,
            measure_fn=measure,
            full_width=self.letter_width,
            indent_x=self.dropcap_size + self.dropcap_gap,
            dropcap_lines=3,
            line_height=33,
            stanza_gap=16,
            divider_height=26,
        )

    def _build_radial_glow(self, size, rgb, max_alpha=64):
        sz = 64
        surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c = sz * 0.5
        for y in range(sz):
            for x in range(sz):
                d = math.hypot(x - c, y - c) / c
                if d < 1.0:
                    a = int(((1.0 - d) ** 2.15) * max_alpha)
                    surf.set_at((x, y), (*rgb, a))
        return pygame.transform.smoothscale(surf, (size, size))

    def _build_vignette(self):
        vw, vh = 160, 90
        surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
        cx, cy = vw * 0.5, vh * 0.5
        for y in range(vh):
            for x in range(vw):
                d = math.hypot((x - cx) / (vw * 0.52), (y - cy) / (vh * 0.54))
                if d > 0.42:
                    a = min(215, int(((d - 0.42) / 0.72) ** 1.65 * 215))
                    surf.set_at((x, y), (6, 5, 8, a))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))

    def start(self):
        self.time = 0.0
        self.state = "CLOCK_FADE_IN"
        self.state_timer = 0.0
        self.fade_alpha = 255.0
        self.gold_veil_alpha = 0.0
        self.flash_alpha = 0.0
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._tick_accum = 0.0

        self.shown_chars = 0.0
        self._last_quill_char = 0
        self.seal_anim = 0.0
        self.seal_stamped = False
        self.skip_hovered = False
        self._prev_skip_hovered = False

        audio.set_bgm_duck(0.80)
        audio.play_bgm("gameover", fade_sec=1.4)
        audio.play("timer_tick", volume_scale=0.55)

    def _enter_clock_phase(self, phase_name):
        self.state = phase_name
        self.state_timer = 0.0
        self._tick_accum = 0.0

        if phase_name == "HOUR_12_SUN":
            audio.play("dawn_chime", volume_scale=0.68)
        elif phase_name == "WARP_12_TO_3":
            audio.play("timer_tick", volume_scale=0.80)
        elif phase_name == "HOUR_3_ECLIPSE":
            self.flash_color = (212, 72, 36)
            self.flash_alpha = 155.0
            self.shake_strength = 9.0
            self.shake_timer = 0.48
            audio.play("day_end_bell", volume_scale=0.92)
            audio.play("bill_failed", volume_scale=0.52)
        elif phase_name == "SWEEP_3_TO_6":
            audio.play("timer_tick", volume_scale=0.72)
        elif phase_name == "HOUR_6_HAND":
            self.flash_color = GOLD_MID
            self.flash_alpha = 65.0
            audio.play("timer_urgent", volume_scale=0.50)
        elif phase_name == "SWEEP_6_TO_9":
            audio.play("timer_tick", volume_scale=0.68)
        elif phase_name == "HOUR_9_TREE":
            self.flash_color = GOLD_BRIGHT
            self.flash_alpha = 95.0
            audio.play("dawn_chime", volume_scale=0.82)
            audio.play("upgrade_keystone", volume_scale=0.45)
        elif phase_name == "CLOCK_TO_LETTER":
            audio.play("paper_slide", volume_scale=0.62)

    def _enter_letter_act(self):
        self.state = "LETTER_FADE_IN"
        self.state_timer = 0.0
        self.fade_alpha = 0.0
        self.gold_veil_alpha = 255.0
        self.shown_chars = 0.0
        self._last_quill_char = 0
        self.seal_anim = 0.0
        self.seal_stamped = False
        audio.play("page_flip", volume_scale=0.72)
        audio.set_bgm_duck(0.68)
        audio.play_bgm("guild", fade_sec=1.5)

    def request_skip(self):
        if self.state == "FADE_TO_GAME":
            return
        self.state = "FADE_TO_GAME"
        self.state_timer = 0.0
        audio.play_confirm()
        audio.stop_bgm(fade_sec=0.45)

    def advance(self):
        """Gently step forward on click / Space / Enter without interrupting pacing unfairly."""
        if self.state in CLOCK_PHASE_DURATIONS:
            # Jump cleanly to the next cardinal milestone (or into Act II letter from Hour IX)
            next_targets = {
                "CLOCK_FADE_IN": "HOUR_12_SUN",
                "HOUR_12_SUN": "WARP_12_TO_3",
                "WARP_12_TO_3": "HOUR_3_ECLIPSE",
                "HOUR_3_ECLIPSE": "SWEEP_3_TO_6",
                "SWEEP_3_TO_6": "HOUR_6_HAND",
                "HOUR_6_HAND": "SWEEP_6_TO_9",
                "SWEEP_6_TO_9": "HOUR_9_TREE",
                "HOUR_9_TREE": "CLOCK_TO_LETTER",
                "CLOCK_TO_LETTER": "LETTER",
            }
            nxt = next_targets.get(self.state, "LETTER")
            self.fade_alpha = 0.0
            if nxt == "LETTER":
                self._enter_letter_act()
            else:
                self._enter_clock_phase(nxt)
            return "CLICK"

        if self.state == "LETTER_FADE_IN":
            self.gold_veil_alpha = 0.0
            self.state = "LETTER_WRITING"
            self.state_timer = 0.0
            return "CLICK"

        if self.state == "LETTER_WRITING":
            self.shown_chars = float(self.letter_total_chars)
            self.state = "LETTER_READY"
            self.state_timer = 0.0
            if not self.seal_stamped:
                self.seal_stamped = True
                self.seal_anim = 0.0
                audio.play("paper_grip", volume_scale=0.75)
            return "CLICK"

        if self.state == "LETTER_READY":
            self.state = "FADE_TO_GAME"
            self.state_timer = 0.0
            audio.play("dawn_chime", volume_scale=0.78)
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
            self.flash_alpha = max(0.0, self.flash_alpha - dt_c * 290.0)
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt_c)

        # Drift atmospheric golden motes
        upward_boost = 1.45 if self.state in ("HOUR_6_HAND", "HOUR_9_TREE", "CLOCK_TO_LETTER") else 1.0
        for m in self.motes:
            m["y"] -= m["vy"] * upward_boost * dt_c
            m["x"] += (m["vx"] + math.sin(self.time * 1.3 + m["phase"]) * 8.0) * dt_c
            if m["y"] < -10:
                m["y"] = HEIGHT + 10
                m["x"] = (m["x"] + 113.0) % WIDTH

        if mouse_pos is not None and self.skip_rect is not None and self.state != "FADE_TO_GAME":
            self.skip_hovered = self.skip_rect.collidepoint(mouse_pos)
            if self.skip_hovered and not self._prev_skip_hovered:
                audio.play_hover()
            self._prev_skip_hovered = self.skip_hovered
        else:
            self.skip_hovered = False
            self._prev_skip_hovered = False

        # --- Act I: Clockwork Sequence ---
        if self.state in CLOCK_PHASE_DURATIONS:
            dur = CLOCK_PHASE_DURATIONS[self.state]
            progress = clamp01(self.state_timer / dur)

            if self.state == "CLOCK_FADE_IN":
                self.fade_alpha = 255.0 * (1.0 - ease_out_cubic(progress))
                self._tick_accum += dt_c
                if self._tick_accum >= 0.85:
                    self._tick_accum -= 0.85
                    audio.play("timer_tick", volume_scale=0.38)
            else:
                self.fade_alpha = 0.0

            if self.state in ("WARP_12_TO_3", "SWEEP_3_TO_6", "SWEEP_6_TO_9"):
                self._tick_accum += dt_c
                interval = 0.38 if self.state == "WARP_12_TO_3" else 0.45
                if self._tick_accum >= interval and progress < 0.88:
                    self._tick_accum -= interval
                    audio.play("timer_tick", volume_scale=0.45)

            if self.state == "CLOCK_TO_LETTER":
                # Luminous antique-gold dissolve into the parchment
                veil_p = clamp01((progress - 0.35) / 0.65)
                self.gold_veil_alpha = 255.0 * ease_in_out_cubic(veil_p)
            else:
                self.gold_veil_alpha = 0.0

            if self.state_timer >= dur:
                idx = CLOCK_PHASE_NAMES.index(self.state)
                if idx + 1 < len(CLOCK_PHASE_NAMES):
                    self._enter_clock_phase(CLOCK_PHASE_NAMES[idx + 1])
                else:
                    self._enter_letter_act()

        # --- Act II: Fullscreen Illuminated Medieval Letter ---
        elif self.state == "LETTER_FADE_IN":
            self.fade_alpha = 0.0
            self.gold_veil_alpha = max(0.0, self.gold_veil_alpha - dt_c * 240.0)
            if self.gold_veil_alpha <= 0.0 and self.state_timer >= 0.95:
                self.state = "LETTER_WRITING"
                self.state_timer = 0.0

        elif self.state == "LETTER_WRITING":
            self.fade_alpha = 0.0
            self.gold_veil_alpha = 0.0
            self.shown_chars = min(
                float(self.letter_total_chars),
                self.shown_chars + self.letter_write_speed * dt_c,
            )
            cur_int = int(self.shown_chars)
            if cur_int - self._last_quill_char >= 22:
                self._last_quill_char = cur_int
                audio.play("ui_hover", volume_scale=0.26, cooldown_override=0.22)

            if self.shown_chars >= self.letter_total_chars:
                self.state = "LETTER_READY"
                self.state_timer = 0.0
                if not self.seal_stamped:
                    self.seal_stamped = True
                    self.seal_anim = 0.0
                    audio.play("paper_grip", volume_scale=0.78)

        elif self.state == "LETTER_READY":
            self.fade_alpha = 0.0
            self.seal_anim = min(1.0, self.seal_anim + dt_c * 3.4)

        elif self.state == "FADE_TO_GAME":
            self.fade_alpha = min(255.0, self.fade_alpha + dt_c * 320.0)
            if self.fade_alpha >= 255.0:
                audio.set_bgm_duck(1.0)
                return "DONE"

        return None

    # -----------------------------------------------------------------------
    # Rendering — Act I: Obsidian & Molten Gold Clock
    # -----------------------------------------------------------------------

    def _current_clock_state(self):
        if self.state in CLOCK_PHASE_DURATIONS:
            dur = CLOCK_PHASE_DURATIONS[self.state]
            return compute_clock_state(self.state, self.state_timer / dur)
        return compute_clock_state("CLOCK_TO_LETTER", 1.0)

    def _draw_engraved_bg_arcs(self, screen, cam_x, cam_y, zoom):
        """Subtle obsidian-gold celestial guide arcs framing the dark void around the clock."""
        cx = int(WIDTH * 0.5 - cam_x * DIAL_BASE_DIAMETER * zoom * 0.35)
        cy = int(HEIGHT * 0.5 - cam_y * DIAL_BASE_DIAMETER * zoom * 0.35)
        for radius, col in ((420, (36, 26, 14)), (560, (28, 20, 12)), (710, (22, 16, 10))):
            pygame.draw.circle(screen, col, (cx, cy), int(radius * (0.85 + 0.15 * zoom)), 1)

    def _draw_clock_dial_cropped(self, screen, center_x, center_y, dial_px):
        """Render only the on-screen region of the 1200x1200 clock dial at crisp zoom."""
        src_w, src_h = self.clock_dial.get_size()
        left = center_x - dial_px * 0.5
        top = center_y - dial_px * 0.5

        vis_x0 = max(0.0, left)
        vis_y0 = max(0.0, top)
        vis_x1 = min(float(WIDTH), left + dial_px)
        vis_y1 = min(float(HEIGHT), top + dial_px)
        if vis_x1 <= vis_x0 or vis_y1 <= vis_y0:
            return

        u0 = max(0, int(math.floor(((vis_x0 - left) / dial_px) * src_w)))
        v0 = max(0, int(math.floor(((vis_y0 - top) / dial_px) * src_h)))
        u1 = min(src_w, int(math.ceil(((vis_x1 - left) / dial_px) * src_w)))
        v1 = min(src_h, int(math.ceil(((vis_y1 - top) / dial_px) * src_h)))
        if u1 <= u0 or v1 <= v0:
            return

        dst_x = left + (u0 / src_w) * dial_px
        dst_y = top + (v0 / src_h) * dial_px
        dst_w = max(1, int(round(((u1 - u0) / src_w) * dial_px)))
        dst_h = max(1, int(round(((v1 - v0) / src_h) * dial_px)))

        sub = self.clock_dial.subsurface((u0, v0, u1 - u0, v1 - v0))
        scaled = pygame.transform.smoothscale(sub, (dst_w, dst_h))
        screen.blit(scaled, (int(round(dst_x)), int(round(dst_y))))

    def _draw_gilded_clock_hand(self, screen, cx, cy, dial_px, angle_deg):
        """Draw a sculpted two-tone molten-gold Gothic clock spear pointing at the active hour."""
        rad = math.radians(angle_deg - 90.0)
        ca, sa = math.cos(rad), math.sin(rad)
        px, py = -sa, ca

        # Hand extends gracefully from the center pivot to the inner bezel of the cardinal medallion
        tip_len = dial_px * 0.148
        tail_len = dial_px * 0.072
        shoulder_len = dial_px * 0.042
        half_w = max(3.0, dial_px * 0.013)
        tail_w = max(2.0, dial_px * 0.008)

        tip = (cx + ca * tip_len, cy + sa * tip_len)
        tail = (cx - ca * tail_len, cy - sa * tail_len)
        sh_l = (cx + ca * shoulder_len + px * half_w, cy + sa * shoulder_len + py * half_w)
        sh_r = (cx + ca * shoulder_len - px * half_w, cy + sa * shoulder_len - py * half_w)
        base_l = (cx - ca * (tail_len * 0.42) + px * tail_w, cy - sa * (tail_len * 0.42) + py * tail_w)
        base_r = (cx - ca * (tail_len * 0.42) - px * tail_w, cy - sa * (tail_len * 0.42) - py * tail_w)

        # Subtle dark drop shadow beneath the hand
        sh_off = max(2, int(dial_px * 0.004))
        shadow_pts = [(x + sh_off, y + sh_off) for (x, y) in (tail, base_l, sh_l, tip, sh_r, base_r)]
        pygame.draw.polygon(screen, (6, 4, 8), shadow_pts)

        # Two-tone engraved molten gold facets (bright half + burnished bronze half)
        pygame.draw.polygon(screen, GOLD_BRIGHT, [tail, base_l, sh_l, tip])
        pygame.draw.polygon(screen, GOLD_BRONZE, [tail, base_r, sh_r, tip])
        pygame.draw.polygon(screen, (255, 240, 184), [tail, base_l, sh_l, tip, sh_r, base_r], max(1, int(dial_px * 0.0022)))

        # Pierced ornate diamond ring near the spear tip
        ring_r = max(3, int(dial_px * 0.014))
        ring_cx = int(round(cx + ca * (tip_len * 0.72)))
        ring_cy = int(round(cy + sa * (tip_len * 0.72)))
        pygame.draw.circle(screen, OBSIDIAN_BG, (ring_cx, ring_cy), ring_r)
        pygame.draw.circle(screen, GOLD_BRIGHT, (ring_cx, ring_cy), ring_r, max(2, int(dial_px * 0.003)))

        # Central embossed gold pivot boss
        boss_r = max(8, int(dial_px * 0.028))
        pygame.draw.circle(screen, (28, 19, 10), (int(round(cx)), int(round(cy))), boss_r + 3)
        pygame.draw.circle(screen, GOLD_MID, (int(round(cx)), int(round(cy))), boss_r)
        pygame.draw.circle(screen, GOLD_BRIGHT, (int(round(cx)), int(round(cy))), max(4, int(boss_r * 0.62)), max(2, int(boss_r * 0.16)))
        pygame.draw.circle(screen, OBSIDIAN_BG, (int(round(cx)), int(round(cy))), max(2, int(boss_r * 0.25)))

    def _draw_eclipse_warp_fx(self, screen, warp_strength):
        """Render soft obsidian shadow eclipse sweep & molten ember corona during 12 -> 3 warp."""
        if warp_strength <= 0.02:
            return
        # Soft atmospheric darkening across the frame
        dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dark.fill((8, 5, 10, int(min(130, warp_strength * 115))))
        screen.blit(dark, (0, 0))

        # Sweeping soft radial eclipse shadow & molten-ember aura crossing from XII toward III
        sweep_x = int(WIDTH * (0.34 + 0.28 * warp_strength))
        sweep_y = int(HEIGHT * (0.34 + 0.16 * warp_strength))
        ember_sz = int(340 + 220 * warp_strength)
        emb = pygame.transform.smoothscale(self.glow_ember, (ember_sz, ember_sz))
        emb.set_alpha(int(min(220, warp_strength * 205)))
        screen.blit(emb, emb.get_rect(center=(sweep_x, sweep_y)))

        sh_sz = int(260 + 180 * warp_strength)
        sh = pygame.transform.smoothscale(self.eclipse_shadow, (sh_sz, sh_sz))
        sh.set_alpha(int(min(235, warp_strength * 225)))
        screen.blit(sh, sh.get_rect(center=(sweep_x, sweep_y)))

    def _draw_clock_act(self, screen):
        st = self._current_clock_state()
        zoom = st["zoom"]
        dial_px = DIAL_BASE_DIAMETER * zoom

        ox, oy = 0.0, 0.0
        if self.shake_timer > 0.0:
            amp = self.shake_strength * (self.shake_timer / 0.48)
            ox = math.sin(self.time * 66.0) * amp
            oy = math.cos(self.time * 58.0) * amp * 0.72

        if st["warp"] > 0.05:
            ox += math.sin(self.time * 38.0) * 2.5 * st["warp"]
            oy += math.cos(self.time * 31.0) * 2.0 * st["warp"]

        center_x = WIDTH * 0.5 - st["cam_x"] * dial_px + ox
        center_y = HEIGHT * 0.5 - st["cam_y"] * dial_px + oy

        screen.fill(OBSIDIAN_BG)
        self._draw_engraved_bg_arcs(screen, st["cam_x"], st["cam_y"], zoom)

        # Ambient warm glow behind the active cardinal medallion
        active_idx = st["active_hour"]
        if 0 <= active_idx < len(CLOCK_HOURS):
            ah = CLOCK_HOURS[active_idx]
            ax = center_x + ah["pos"][0] * dial_px
            ay = center_y + ah["pos"][1] * dial_px
            pulse = 0.94 + math.sin(self.time * 3.2) * 0.06
            glow_src = self.glow_ember if ah["id"] == "eclipse" else self.glow_gold
            g_size = int(round(dial_px * 0.42 * pulse))
            if g_size > 16:
                gs = pygame.transform.smoothscale(glow_src, (g_size, g_size))
                gs.set_alpha(int(255 * st["glow_strength"]))
                screen.blit(gs, (int(round(ax - g_size * 0.5)), int(round(ay - g_size * 0.5))))

        # 1. Engraved Obsidian & Molten Gold Astronomical Dial
        self._draw_clock_dial_cropped(screen, center_x, center_y, dial_px)

        # 2. Four High-Res Woodcut Medallions inlaid at XII, III, VI, IX
        med_px = max(12, int(round(MEDALLION_DIAM_NORM * dial_px)))
        for idx, hour in enumerate(CLOCK_HOURS):
            mx = center_x + hour["pos"][0] * dial_px
            my = center_y + hour["pos"][1] * dial_px
            if mx + med_px < 0 or mx - med_px > WIDTH or my + med_px < 0 or my - med_px > HEIGHT:
                continue
            med_src = self.medallions[hour["id"]]
            ms = pygame.transform.smoothscale(med_src, (med_px, med_px))
            # Softly dim inactive medallions to burnished bronze when zoomed onto another hour
            if active_idx >= 0 and idx != active_idx and zoom > 1.25:
                dim = pygame.Surface((med_px, med_px), pygame.SRCALPHA)
                dim.fill((118, 102, 82, 255))
                ms.blit(dim, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            screen.blit(ms, ms.get_rect(center=(int(round(mx)), int(round(my)))))

            # Molten gold pulse ring on active medallion
            if idx == active_idx and st["glow_strength"] > 0.35:
                ring_col = (232, 112, 54) if hour["id"] == "eclipse" else GOLD_BRIGHT
                ring_r = int(round(med_px * 0.505))
                ring_surf = pygame.Surface((ring_r * 2 + 12, ring_r * 2 + 12), pygame.SRCALPHA)
                rc = ring_r + 6
                alpha = int(110 + 75 * math.sin(self.time * 3.8))
                pygame.draw.circle(ring_surf, (*ring_col, max(0, min(255, alpha))), (rc, rc), ring_r, 3)
                screen.blit(ring_surf, ring_surf.get_rect(center=(int(round(mx)), int(round(my)))))

        # 3. Sculpted Animated Gilded Clock Hand
        self._draw_gilded_clock_hand(screen, center_x, center_y, dial_px, st["hand_deg"])

        # 4. Eclipse Warp Effects (12 -> 3)
        self._draw_eclipse_warp_fx(screen, st["warp"])

        # 5. Atmospheric Molten-Gold Dust / Ember Motes
        mote_col = CLOCK_HOURS[active_idx]["mote_rgb"] if 0 <= active_idx < len(CLOCK_HOURS) else GOLD_MID
        for m in self.motes:
            twinkle = 0.55 + 0.45 * math.sin(self.time * 2.6 + m["phase"])
            col = (
                int(mote_col[0] * twinkle),
                int(mote_col[1] * twinkle),
                int(mote_col[2] * twinkle),
            )
            pygame.draw.rect(screen, col, (int(m["x"]), int(m["y"]), m["size"], m["size"]))

        screen.blit(self.vignette, (0, 0))

        if self.flash_alpha > 2.0:
            fl = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fl.fill((*self.flash_color, int(min(255.0, self.flash_alpha))))
            screen.blit(fl, (0, 0))

    # -----------------------------------------------------------------------
    # Rendering — Act II: Fullscreen Illuminated Medieval Letter
    # -----------------------------------------------------------------------

    def _draw_illuminated_dropcap(self, screen, x, y, size, alpha=255):
        """Draw an ornate vermilion-and-molten-gold illuminated drop-cap box."""
        box = pygame.Surface((size, size), pygame.SRCALPHA)
        # Outer obsidian outline & antique gold double border
        pygame.draw.rect(box, (28, 16, 12, alpha), (0, 0, size, size), border_radius=4)
        pygame.draw.rect(box, (*PARCHMENT_CRIMSON, alpha), (3, 3, size - 6, size - 6), border_radius=3)
        pygame.draw.rect(box, (*GOLD_MID, alpha), (3, 3, size - 6, size - 6), width=3, border_radius=3)
        pygame.draw.rect(box, (*GOLD_BRIGHT, alpha), (8, 8, size - 16, size - 16), width=1, border_radius=2)

        # Subtle corner gilded filigree dots
        for cx, cy in ((14, 14), (size - 14, 14), (14, size - 14), (size - 14, size - 14)):
            pygame.draw.circle(box, (*GOLD_BRIGHT, alpha), (cx, cy), 3)

        # Embossed molten-gold serif initial
        ch_sh = self.dropcap_font.render(LETTER_DROP_CAP, True, (42, 14, 10))
        ch = self.dropcap_font.render(LETTER_DROP_CAP, True, (252, 224, 138))
        ch_sh.set_alpha(alpha)
        ch.set_alpha(alpha)
        tx = (size - ch.get_width()) // 2
        ty = (size - ch.get_height()) // 2 + 1
        box.blit(ch_sh, (tx + 2, ty + 3))
        box.blit(ch, (tx, ty))
        screen.blit(box, (x, y))

    def _draw_wax_seal(self, screen, cx, cy, anim):
        """Draw a sculpted crimson wax seal with a tiny embossed gold hand emblem."""
        if anim <= 0.01:
            return
        scale = 1.32 - 0.32 * ease_out_cubic(anim)
        alpha = int(min(255, anim * 340))
        rad = int(round(30 * scale))
        surf_sz = rad * 2 + 18
        sc = surf_sz // 2
        seal = pygame.Surface((surf_sz, surf_sz), pygame.SRCALPHA)

        # Soft drop shadow on parchment
        pygame.draw.circle(seal, (48, 28, 16, int(alpha * 0.45)), (sc + 3, sc + 4), rad + 1)

        # Slightly irregular wax rim scallops
        for i in range(12):
            ang = i * math.tau / 12.0
            sx = sc + int(math.cos(ang) * (rad * 0.88))
            sy = sc + int(math.sin(ang) * (rad * 0.88))
            pygame.draw.circle(seal, (118, 26, 22, alpha), (sx, sy), max(4, int(rad * 0.24)))

        # Main crimson wax disc & pressed inner well
        pygame.draw.circle(seal, (148, 34, 28, alpha), (sc, sc), rad)
        pygame.draw.circle(seal, (104, 20, 18, alpha), (sc, sc), int(rad * 0.78), 3)
        pygame.draw.circle(seal, (176, 52, 42, alpha), (sc - 3, sc - 3), int(rad * 0.68), 1)

        # Subtle gilded embossed emblem in center
        if self.hand_icon_small is not None:
            icon_sz = max(12, int(round(24 * scale)))
            ico = pygame.transform.smoothscale(self.hand_icon_small, (icon_sz, icon_sz)).copy()
            # Tint golden-crimson embossed relief
            ico.fill((236, 188, 102, 255), special_flags=pygame.BLEND_RGBA_MULT)
            ico.set_alpha(int(alpha * 0.92))
            seal.blit(ico, ico.get_rect(center=(sc, sc)))
        else:
            pygame.draw.circle(seal, (*GOLD_BRIGHT, alpha), (sc, sc), int(rad * 0.35), 2)

        screen.blit(seal, seal.get_rect(center=(cx, cy)))

    def _draw_letter_act(self, screen):
        screen.blit(self.parchment_bg, (0, 0))

        # Soft warm candle-like ambient vignette around the parchment edges
        soft_vig = self.vignette.copy()
        soft_vig.set_alpha(72)
        screen.blit(soft_vig, (0, 0))

        ox = self.letter_origin_x
        oy = self.letter_origin_y

        # Ornate illuminated drop-cap appears cleanly as the parchment settles
        drop_alpha = 255 if self.state != "LETTER_FADE_IN" else int(255 * clamp01(1.0 - self.gold_veil_alpha / 255.0))
        self._draw_illuminated_dropcap(screen, ox, oy + 4, self.dropcap_size, alpha=drop_alpha)

        # Slow medieval ink calligraphy reveal with subtle fresh-ink drying fade
        shown = self.shown_chars
        for item in self.letter_items:
            kind = item["kind"]
            iy = oy + item["y"]

            if kind == "divider":
                if shown >= item["char_start"] and item["char_start"] > 0:
                    div_alpha = int(min(185, (shown - item["char_start"] + 1.0) * 32.0))
                    mid_x = ox + self.letter_width // 2
                    div_s = pygame.Surface((260, 16), pygame.SRCALPHA)
                    pygame.draw.line(div_s, (*PARCHMENT_INK_MUTED, div_alpha), (12, 8), (112, 8), 1)
                    pygame.draw.line(div_s, (*PARCHMENT_INK_MUTED, div_alpha), (148, 8), (248, 8), 1)
                    # Small gilded diamond ornament in the center
                    pts = [(130, 3), (136, 8), (130, 13), (124, 8)]
                    pygame.draw.polygon(div_s, (*GOLD_MID, div_alpha), pts)
                    pygame.draw.polygon(div_s, (*PARCHMENT_INK_MUTED, div_alpha), pts, 1)
                    screen.blit(div_s, (mid_x - 130, iy - 8))
                continue

            if shown <= item["char_start"]:
                continue

            font = self.emphasis_font if kind == "emphasis" else self.letter_font
            ink_col = PARCHMENT_CRIMSON if kind == "emphasis" else PARCHMENT_INK
            text = item["text"]
            local_shown = min(float(len(text)), shown - item["char_start"])
            full_count = int(local_shown)

            # Solid settled portion of the line
            settled_n = max(0, full_count - 4) if local_shown < len(text) else len(text)
            lx = ox + item["x"]
            if kind == "emphasis":
                # Clean left-indented dramatic signature line well clear of the wax seal
                lx = ox + 12

            if settled_n > 0:
                surf = font.render(text[:settled_n], True, ink_col)
                screen.blit(surf, (lx, iy))

            # Freshly inked trailing characters smoothly darkening into the parchment
            if settled_n < len(text) and full_count > settled_n:
                cursor_x = lx + (font.size(text[:settled_n])[0] if settled_n > 0 else 0)
                for ci in range(settled_n, min(len(text), full_count + 1)):
                    ch = text[ci]
                    frac = clamp01(local_shown - ci)
                    if frac <= 0.01:
                        continue
                    ch_surf = font.render(ch, True, ink_col)
                    ch_surf.set_alpha(int(55 + 200 * ease_out_cubic(frac)))
                    screen.blit(ch_surf, (cursor_x, iy))
                    cursor_x += ch_surf.get_width()

        # Crimson wax seal & gentle click prompt seated cleanly inside the parchment margins
        if self.state == "LETTER_READY":
            seal_x = ox + self.letter_width - 52
            seal_y = min(546, oy + self.letter_total_h - 6)
            self._draw_wax_seal(screen, seal_x, seal_y, self.seal_anim)

            if self.seal_anim >= 0.65:
                pulse = 135 + int(math.sin(self.time * 4.0) * 75)
                prompt = self.prompt_font.render("[ Click / Space to Begin ]", True, PARCHMENT_INK_MUTED)
                prompt.set_alpha(max(45, min(255, pulse)))
                screen.blit(prompt, (seal_x - prompt.get_width() - 46, seal_y - prompt.get_height() // 2))

    # -----------------------------------------------------------------------
    # Shared Chrome & Master Draw
    # -----------------------------------------------------------------------

    def _draw_skip_button(self, screen):
        if self.state == "FADE_TO_GAME":
            return
        rect = self.skip_rect
        is_letter = self.state in ("LETTER_FADE_IN", "LETTER_WRITING", "LETTER_READY")

        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        if is_letter:
            bg = (58, 36, 22, 225) if self.skip_hovered else (36, 22, 14, 185)
            border = GOLD_BRIGHT if self.skip_hovered else GOLD_MID
            txt_col = GOLD_BRIGHT if self.skip_hovered else (244, 228, 196)
        else:
            bg = (34, 26, 16, 215) if self.skip_hovered else (14, 11, 14, 140)
            border = GOLD_BRIGHT if self.skip_hovered else (128, 96, 44)
            txt_col = GOLD_BRIGHT if self.skip_hovered else (196, 164, 102)

        pygame.draw.rect(surf, bg, (0, 0, rect.w, rect.h), border_radius=5)
        screen.blit(surf, rect.topleft)
        pygame.draw.rect(screen, border, rect, width=1 if not self.skip_hovered else 2, border_radius=5)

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
            if self.shown_chars > 0.0 or self.seal_stamped:
                self._draw_letter_act(screen)
            else:
                self._draw_clock_act(screen)

        if self.gold_veil_alpha > 1.0:
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((232, 204, 146, int(min(255.0, self.gold_veil_alpha))))
            screen.blit(veil, (0, 0))

        self._draw_skip_button(screen)

        if self.fade_alpha > 1.0:
            fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fade.fill((*OBSIDIAN_BG, int(min(255.0, self.fade_alpha))))
            screen.blit(fade, (0, 0))
