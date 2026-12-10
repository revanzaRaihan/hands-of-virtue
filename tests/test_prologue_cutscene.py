import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from prologue_cutscene import (
    BEDROOM_LINES,
    PROLOGUE_SLIDES,
    PrologueCutscene,
    compute_ken_burns_crop,
)
from settings import ASSETS_DIR, HEIGHT, WIDTH


class PrologueCutsceneTests(unittest.TestCase):
    def test_all_prologue_artwork_assets_exist(self):
        for slide in PROLOGUE_SLIDES:
            path = os.path.join(ASSETS_DIR, slide["image"])
            self.assertTrue(os.path.exists(path), f"Missing asset {path}")
        self.assertTrue(os.path.exists(os.path.join(ASSETS_DIR, "prologue_bedroom.png")))

    def test_ken_burns_crop_stays_within_frame_bounds(self):
        for zoom in (1.0, 1.08, 1.15, 1.4):
            for px in (0.0, 0.25, 0.5, 0.75, 1.0):
                for py in (0.0, 0.5, 1.0):
                    cx, cy, cw, ch = compute_ken_burns_crop(WIDTH, HEIGHT, zoom, px, py)
                    self.assertGreaterEqual(cx, 0)
                    self.assertGreaterEqual(cy, 0)
                    self.assertLessEqual(cx + cw, WIDTH)
                    self.assertLessEqual(cy + ch, HEIGHT)

    def test_full_prologue_progression_slides_to_bedroom_to_done(self):
        scene = PrologueCutscene(headless=True)
        scene.start()
        self.assertEqual(scene.state, "SLIDE_FADE_IN")
        self.assertEqual(scene.slide_idx, 0)

        # Advance through all 4 slides and every line in each slide
        for expected_idx, slide in enumerate(PROLOGUE_SLIDES):
            # Finish fade-in
            for _ in range(40):
                if scene.state == "SLIDE_SHOW":
                    break
                scene.update(0.04)
            self.assertEqual(scene.state, "SLIDE_SHOW")
            self.assertEqual(scene.slide_idx, expected_idx)

            for line_i in range(len(slide["lines"])):
                self.assertEqual(scene.line_idx, line_i)
                # First advance completes typing, second advances line/slide
                scene.advance()
                scene.advance()

            self.assertEqual(scene.state, "SLIDE_FADE_OUT")
            # Let fade-out complete
            for _ in range(80):
                if scene.state != "SLIDE_FADE_OUT":
                    break
                scene.update(0.04)

        # After last slide ("hand_crawl"), we enter BLACK_REST -> BED_FADE_IN -> LADY_WALK_IN -> BED_SCROLL_OPEN -> BED_DIALOGUE
        self.assertEqual(scene.state, "BLACK_REST")

        visited = set()
        for _ in range(250):
            visited.add(scene.state)
            if scene.state == "BED_DIALOGUE":
                break
            scene.update(0.04)

        self.assertIn("BED_FADE_IN", visited)
        self.assertIn("LADY_WALK_IN", visited)
        self.assertIn("BED_SCROLL_OPEN", visited)
        self.assertEqual(scene.state, "BED_DIALOGUE")

        # Advance through all bedroom lines with Lady
        for line_i in range(len(BEDROOM_LINES)):
            self.assertEqual(scene.line_idx, line_i)
            scene.advance()  # reveal full line
            scene.advance()  # advance to next line or close scroll

        self.assertEqual(scene.state, "BED_SCROLL_CLOSE")

        result = None
        for _ in range(120):
            result = scene.update(0.04)
            if result == "DONE":
                break
        self.assertEqual(result, "DONE")

    def test_skip_immediately_fades_out_to_done(self):
        scene = PrologueCutscene(headless=True)
        scene.start()
        scene.request_skip()
        self.assertEqual(scene.state, "FADE_TO_GAME")

        result = None
        for _ in range(80):
            result = scene.update(0.04)
            if result == "DONE":
                break
        self.assertEqual(result, "DONE")


if __name__ == "__main__":
    unittest.main()
