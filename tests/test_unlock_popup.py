import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from skill_tree import SkillTree
from unlock_popup import (
    DISMISS_LOCKOUT_SEC,
    STAGE_CHARGE_END,
    STAGE_CYCLE_DURATION,
    STAGE_SINGLE_END,
    STAGE_SPLIT_END,
    UnlockHighlightPopup,
    compute_dual_unlock_stage,
)


class UnlockPopupAnimationTests(unittest.TestCase):
    def test_stage_progression_from_single_hand_to_split_to_parallel_flurry(self):
        # 1. SINGLE phase: 1 hand centered
        s_single = compute_dual_unlock_stage(0.35)
        self.assertEqual(s_single["phase"], "SINGLE")
        self.assertEqual(len(s_single["hands"]), 1)
        self.assertAlmostEqual(s_single["hands"][0]["dx"], 0.0, places=5)
        self.assertEqual(s_single["hands"][0]["anim"], "punch")

        # 2. CHARGE phase: still 1 hand gathering energy
        s_charge = compute_dual_unlock_stage((STAGE_SINGLE_END + STAGE_CHARGE_END) * 0.5)
        self.assertEqual(s_charge["phase"], "CHARGE")
        self.assertEqual(len(s_charge["hands"]), 1)
        self.assertIsNotNone(s_charge["charge_progress"])

        # 3. SPLIT phase: 1 hand splits symmetrically into left & right hands with shockwave
        s_split_start = compute_dual_unlock_stage(STAGE_CHARGE_END + 0.04)
        s_split_mid = compute_dual_unlock_stage((STAGE_CHARGE_END + STAGE_SPLIT_END) * 0.5)
        self.assertEqual(s_split_mid["phase"], "SPLIT")
        self.assertEqual(len(s_split_mid["hands"]), 2)
        self.assertGreater(s_split_start["flash_alpha"], 100)
        self.assertIsNotNone(s_split_mid["ring_progress"])
        left_h, right_h = s_split_mid["hands"]
        self.assertEqual(left_h["side"], "left")
        self.assertEqual(right_h["side"], "right")
        self.assertLess(left_h["dx"], -10.0)
        self.assertGreater(right_h["dx"], 10.0)
        self.assertAlmostEqual(left_h["dx"], -right_h["dx"], places=4)

        # 4. FLURRY phase: 2 parallel fists punch repeatedly upward in alternating rhythm
        left_dys = []
        right_dys = []
        left_frames = set()
        right_frames = set()
        for step in range(32):
            t = STAGE_SPLIT_END + step * (1.0 / 60.0)
            st = compute_dual_unlock_stage(t)
            self.assertEqual(st["phase"], "FLURRY")
            self.assertEqual(len(st["hands"]), 2)
            lh, rh = st["hands"]
            self.assertLess(lh["dx"], 0.0)
            self.assertGreater(rh["dx"], 0.0)
            left_dys.append(lh["dy"])
            right_dys.append(rh["dy"])
            left_frames.add(lh["frame_idx"])
            right_frames.add(rh["frame_idx"])

        self.assertLess(min(left_dys), -20.0)
        self.assertGreater(max(left_dys), 4.0)
        self.assertLess(min(right_dys), -20.0)
        self.assertGreater(max(right_dys), 4.0)
        self.assertEqual(left_frames, {0, 1})
        self.assertEqual(right_frames, {0, 1})

        # 5. Seamless loop back to SINGLE on cycle 1
        s_loop = compute_dual_unlock_stage(STAGE_CYCLE_DURATION + 0.1)
        self.assertEqual(s_loop["cycle_index"], 1)
        self.assertEqual(s_loop["phase"], "SINGLE")

    def test_popup_lockout_split_sfx_fires_once_and_close_resets(self):
        popup = UnlockHighlightPopup(headless=True)
        self.assertFalse(popup.active)

        popup.open("dual_hands")
        self.assertTrue(popup.active)
        self.assertFalse(popup.can_dismiss())

        with patch("unlock_popup.audio.play") as mock_play:
            # Advance across lockout
            for _ in range(12):
                popup.update(0.05)
            self.assertGreaterEqual(popup.elapsed, DISMISS_LOCKOUT_SEC)
            self.assertTrue(popup.can_dismiss())

            # Advance through first SPLIT and well into second cycle's SPLIT
            for _ in range(150):
                popup.update(0.05)
            chime_calls = [c for c in mock_play.call_args_list if c.args == ("shiny_chime",)]
            self.assertEqual(len(chime_calls), 1)

        popup.close()
        self.assertFalse(popup.active)
        self.assertIsNone(popup.kind)

    def test_skill_tree_tracks_rapid_punch_node_id(self):
        tree = SkillTree.__new__(SkillTree)
        tree.reset()
        self.assertIn("s_rap1", tree.all_nodes)
        self.assertIsNone(tree.pop_last_bought_node())
        tree.last_bought_node_id = "s_rap1"
        self.assertEqual(tree.pop_last_bought_node(), "s_rap1")
        self.assertIsNone(tree.pop_last_bought_node())


if __name__ == "__main__":
    unittest.main()
