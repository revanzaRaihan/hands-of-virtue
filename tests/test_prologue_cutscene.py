import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from prologue_cutscene import (
    CLOCK_PHASE_NAMES,
    LETTER_STANZAS,
    PROLOGUE_ASSETS,
    PrologueCutscene,
    compute_turning_clock_state,
    layout_dropcap_paragraphs,
)
from settings import ASSETS_DIR


class PrologueCutsceneTests(unittest.TestCase):
    def test_all_forged_prologue_pixel_assets_exist(self):
        for fname in PROLOGUE_ASSETS:
            path = os.path.join(ASSETS_DIR, fname)
            self.assertTrue(os.path.exists(path), f"Missing forged prologue asset: {path}")
            self.assertGreater(os.path.getsize(path), 1024)

    def test_turning_clock_rotates_wheel_through_12_3_6_9_with_eclipse_warp(self):
        s12 = compute_turning_clock_state("HOUR_12_SUN", 0.5)
        self.assertAlmostEqual(s12["wheel_deg"], 0.0, places=3)
        self.assertEqual(s12["active_hour"], 0)
        self.assertFalse(s12["turning"])

        t_mid = compute_turning_clock_state("TURN_12_TO_3", 0.5)
        self.assertTrue(t_mid["turning"])
        self.assertGreater(t_mid["warp"], 0.85)
        self.assertGreater(t_mid["wheel_deg"], 20.0)
        self.assertLess(t_mid["wheel_deg"], 70.0)

        s3 = compute_turning_clock_state("HOUR_3_ECLIPSE", 0.5)
        self.assertAlmostEqual(s3["wheel_deg"], 90.0, places=3)
        self.assertEqual(s3["active_hour"], 1)

        s6 = compute_turning_clock_state("HOUR_6_HAND", 0.5)
        self.assertAlmostEqual(s6["wheel_deg"], 180.0, places=3)
        self.assertEqual(s6["active_hour"], 2)

        s9 = compute_turning_clock_state("HOUR_9_TREE", 0.5)
        self.assertAlmostEqual(s9["wheel_deg"], 270.0, places=3)
        self.assertEqual(s9["active_hour"], 3)

    def test_dropcap_pixel_letter_layout_indents_opening_lines_only(self):
        items, total_chars, total_h = layout_dropcap_paragraphs(
            LETTER_STANZAS,
            measure_fn=lambda s: len(s) * 10,
            full_width=1032,
            indent_x=96,
            dropcap_lines=3,
            line_height=34,
        )
        text_lines = [it for it in items if it["kind"] == "text"]
        self.assertGreater(len(text_lines), 4)
        for line in text_lines[:3]:
            self.assertEqual(line["x"], 96)
        for line in text_lines[3:]:
            self.assertEqual(line["x"], 0)
        self.assertGreater(total_chars, 200)
        self.assertGreater(total_h, 180)

    def test_full_slow_turning_clock_to_pixel_letter_to_done(self):
        scene = PrologueCutscene(headless=True)
        scene.start()
        self.assertEqual(scene.state, "CLOCK_FADE_IN")

        seen_states = {scene.state}
        for _ in range(2200):  # up to 88s at 0.04s steps covering slow clock + slow letter
            res = scene.update(0.04)
            seen_states.add(scene.state)
            self.assertIsNone(res)
            if scene.state == "LETTER_READY":
                break

        for required in (
            "HOUR_12_SUN",
            "TURN_12_TO_3",
            "HOUR_3_ECLIPSE",
            "TURN_3_TO_6",
            "HOUR_6_HAND",
            "TURN_6_TO_9",
            "HOUR_9_TREE",
            "LETTER_WRITING",
            "LETTER_READY",
        ):
            self.assertIn(required, seen_states, f"Never visited state: {required}")

        scene.advance()
        self.assertEqual(scene.state, "FADE_TO_GAME")
        done = None
        for _ in range(40):
            done = scene.update(0.04)
            if done == "DONE":
                break
        self.assertEqual(done, "DONE")

    def test_advance_and_skip_work_cleanly(self):
        scene = PrologueCutscene(headless=True)
        scene.start()
        for _ in range(len(CLOCK_PHASE_NAMES)):
            scene.advance()
        self.assertEqual(scene.state, "LETTER_FADE_IN")
        scene.advance()
        self.assertEqual(scene.state, "LETTER_WRITING")
        scene.advance()
        self.assertEqual(scene.state, "LETTER_READY")

        scene2 = PrologueCutscene(headless=True)
        scene2.start()
        scene2.request_skip()
        self.assertEqual(scene2.state, "FADE_TO_GAME")
        done = None
        for _ in range(40):
            done = scene2.update(0.04)
            if done == "DONE":
                break
        self.assertEqual(done, "DONE")


if __name__ == "__main__":
    unittest.main()
