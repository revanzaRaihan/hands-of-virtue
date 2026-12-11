import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pygame
import ui as hud_ui
from fonts import get_font
from intro import RoundIntro
from round_manager import RoundManager
from settings import HEIGHT, WIDTH
from ui_theme import (
    VALID_VARIANTS,
    draw_ui_badge,
    draw_ui_button,
    draw_ui_divider,
    draw_ui_panel,
    draw_ui_row_highlight,
    get_button_style,
)


class UnifiedUIThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((WIDTH, HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_all_variants_resolve_distinct_hover_and_disabled_styles(self):
        for variant in VALID_VARIANTS:
            normal = get_button_style(variant, hovered=False, disabled=False)
            hover = get_button_style(variant, hovered=True, disabled=False)
            disabled = get_button_style(variant, hovered=True, disabled=True)

            for key in ("bg", "top_hl", "bot_sh", "rim", "inner", "stud", "text"):
                self.assertIn(key, normal)
                self.assertIn(key, hover)
                self.assertIn(key, disabled)

            if variant != "disabled":
                self.assertNotEqual(normal["rim"], hover["rim"])
                self.assertEqual(disabled, get_button_style("disabled", hovered=False))

        # Unknown variant safely falls back to default
        self.assertEqual(
            get_button_style("unknown_variant", hovered=False),
            get_button_style("default", hovered=False),
        )

    def test_ui_primitives_render_without_error(self):
        surf = pygame.Surface((640, 360), pygame.SRCALPHA)
        font = get_font(16, bold=True)

        draw_ui_panel(surf, pygame.Rect(20, 20, 600, 320))
        draw_ui_divider(surf, 60, 580, 72)
        draw_ui_row_highlight(surf, pygame.Rect(40, 90, 560, 36), time_sec=1.2)
        draw_ui_badge(surf, pygame.Rect(40, 140, 160, 40), label="DAY 1", font=font)

        for idx, variant in enumerate(VALID_VARIANTS):
            draw_ui_button(
                surf,
                pygame.Rect(40 + idx * 112, 200, 104, 38),
                label=variant.upper(),
                font=font,
                variant=variant,
                hovered=(idx % 2 == 1),
                disabled=(variant == "disabled"),
            )

    def test_hud_removed_due_bill_and_skip_button(self):
        self.assertFalse(hasattr(hud_ui, "get_skip_day_ui_rect"))

        rm = RoundManager()
        rm.start_playing()
        rm.add_coins(rm.bill + 100)  # Even when bill is covered, neither DUE/PAID nor SKIP should render

        canvas = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        canvas.fill((0, 0, 0, 0))
        font = get_font(22, bold=True)
        hud_ui.draw_hud(canvas, font, rm, slide_progress=1.0, settings_hovered=False)

        # Top-right region below the coin pill (y >= 100, x >= WIDTH - 200) must remain completely transparent
        non_empty = 0
        for y in range(100, 210):
            for x in range(WIDTH - 200, WIDTH):
                if canvas.get_at((x, y)).a > 0:
                    non_empty += 1
        self.assertEqual(non_empty, 0, "Expected top-right area below coin counter to have no DUE or SKIP UI")

    def test_intro_letter_has_no_skip_button(self):
        intro = RoundIntro()
        intro.reset(round_number=2, bill=80)
        self.assertFalse(hasattr(intro, "skip_btn_rect"))
        self.assertFalse(hasattr(intro, "can_skip"))

        # Advance note fully and ensure TAB does not return "SKIP"
        for _ in range(60):
            intro.update(0.05, (640, 360))
        res = intro.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_TAB}))
        self.assertIsNone(res)


if __name__ == "__main__":
    unittest.main()
