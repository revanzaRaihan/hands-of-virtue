import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from prologue_cutscene import (
    CLOCK_ASSETS,
    CLOCK_HOURS,
    CLOCK_PHASE_NAMES,
    LETTER_STANZAS,
    PrologueCutscene,
    compute_clock_state,
    layout_dropcap_paragraphs,
)
from settings import ASSETS_DIR


class PrologueCutsceneTests(unittest.TestCase):
    def test_all_clock_and_parchment_assets_exist(self):
        for fname in CLOCK_ASSETS:
            path = os.path.join(ASSETS_DIR, fname)
            self.assertTrue(os.path.exists(path), f"Missing prologue asset: {path}")
            self.assertGreater(os.path.getsize(path), 1024)

    def test_clock_state_sweeps_through_cardinal_hours_and_eclipse_warp(self):
        s12 = compute_clock_state("HOUR_12_SUN", 1.0)
        self.assertAlmostEqual(s12["hand_deg"], 0.0, places=3)
        self.assertEqual(s12["active_hour"], 0)
        self.assertGreater(s12["zoom"], 2.0)

        w_mid = compute_clock_state("WARP_12_TO_3", 0.5)
        self.assertGreater(w_mid["warp"], 0.8)
        self.assertGreater(w_mid["hand_deg"], 0.0)
        self.assertLess(w_mid["hand_deg"], 110.0)

        s3 = compute_clock_state("HOUR_3_ECLIPSE", 0.5)
        self.assertAlmostEqual(s3["hand_deg"], 90.0, places=3)
        self.assertEqual(s3["active_hour"], 1)

        s6 = compute_clock_state("HOUR_6_HAND", 0.5)
        self.assertAlmostEqual(s6["hand_deg"], 180.0, places=3)
        self.assertEqual(s6["active_hour"], 2)

        s9 = compute_clock_state("HOUR_9_TREE", 0.5)
        self.assertAlmostEqual(s9["hand_deg"], 270.0, places=3)
        self.assertEqual(s9["active_hour"], 3)

        self.assertEqual([h["hour"] for h in CLOCK_HOURS], [12, 3, 6, 9])

    def test_dropcap_paragraph_layout_indents_opening_lines_only(self):
        items, total_chars, total_h = layout_dropcap_paragraphs(
            LETTER_STANZAS,
            measure_fn=lambda s: len(s) * 10,
            full_width=880,
            indent_x=104,
            dropcap_lines=3,
            line_height=32,
        )
        text_lines = [it for it in items if it["kind"] == "text"]
        self.assertGreater(len(text_lines), 4)
        for line in text_lines[:3]:
            self.assertEqual(line["x"], 104)
        for line in text_lines[3:]:
            self.assertEqual(line["x"], 0)
        self.assertGreater(total_chars, 200)
        self.assertGreater(total_h, 200)

        # Character ranges must be strictly non-decreasing
        prev_end = 0
        for it in items:
            self.assertGreaterEqual(it["char_start"], prev_end)
            self.assertGreaterEqual(it["char_end"], it["char_start"])
            prev_end = it["char_end"]

    def test_full_automatic_clock_to_illuminated_letter_to_done(self):
        scene = PrologueCutscene(headless=True)
        scene.start()
        self.assertEqual(scene.state, "CLOCK_FADE_IN")

        seen_states = {scene.state}
        for _ in range(1600):  # up to 64s of simulated time at 0.04s steps
            res = scene.update(0.04)
            seen_states.add(scene.state)
            self.assertIsNone(res)
            if scene.state == "LETTER_READY":
                break

        for required in (
            "HOUR_12_SUN",
            "WARP_12_TO_3",
            "HOUR_3_ECLIPSE",
            "HOUR_6_HAND",
            "HOUR_9_TREE",
            "LETTER_WRITING",
            "LETTER_READY",
        ):
            self.assertIn(required, seen_states, f"Never visited state: {required}")

        # Click on LETTER_READY transitions to FADE_TO_GAME -> DONE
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

        # Skip from mid-prologue finishes cleanly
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
