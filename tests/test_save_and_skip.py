import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from round_manager import RoundManager
from save_manager import SaveManager
from settings import BASE_COMBO_DURATION, ROUND_DURATION
from skill_tree import SkillTree


def _make_headless_skill_tree():
    tree = SkillTree.__new__(SkillTree)
    tree.reset()
    return tree


class SaveManagerTests(unittest.TestCase):
    def test_save_load_summary_and_clear_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "save_progress.json")
            mgr = SaveManager(path=path)

            self.assertFalse(mgr.has_save())
            self.assertIsNone(mgr.load())
            self.assertIsNone(mgr.get_summary())

            ok = mgr.save_state(
                round_number=4,
                total_coins=325,
                bought_nodes=["s_root", "s_dmg1", "s_root", "not_a_real_node"],
                phase="GUILD",
            )
            self.assertTrue(ok)
            self.assertTrue(mgr.has_save())

            loaded = mgr.load()
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["round_number"], 4)
            self.assertEqual(loaded["total_coins"], 325)
            self.assertEqual(loaded["phase"], "GUILD")
            self.assertEqual(loaded["bought_nodes"], ["s_dmg1", "s_root"])

            summary = mgr.get_summary()
            self.assertEqual(
                summary,
                {
                    "round_number": 4,
                    "total_coins": 325,
                    "phase": "GUILD",
                    "upgrades": 2,
                },
            )

            self.assertTrue(mgr.clear())
            self.assertFalse(mgr.has_save())
            self.assertFalse(os.path.exists(path))

    def test_invalid_or_corrupt_save_data_rejected_gracefully(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "save_progress.json")
            mgr = SaveManager(path=path)

            with open(path, "w", encoding="utf-8") as f:
                f.write("{corrupt json")
            self.assertIsNone(mgr.load())

            with open(path, "w", encoding="utf-8") as f:
                json.dump({"round_number": 0, "total_coins": 50}, f)
            self.assertIsNone(mgr.load())

            with open(path, "w", encoding="utf-8") as f:
                json.dump({"round_number": 2, "total_coins": -10}, f)
            self.assertIsNone(mgr.load())

            with open(path, "w", encoding="utf-8") as f:
                json.dump({"round_number": 3, "total_coins": 90, "phase": "UNKNOWN"}, f)
            loaded = mgr.load()
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["phase"], "DAY_START")


class SkipDayAndContinueLogicTests(unittest.TestCase):
    def test_can_skip_day_requires_enough_funds_for_bill(self):
        rm = RoundManager()
        rm.start_playing()
        self.assertFalse(rm.can_skip_day())
        self.assertFalse(rm.skip_day())
        self.assertEqual(rm.state, "PLAYING")

        rm.add_coins(rm.bill - 1)
        self.assertFalse(rm.can_skip_day())
        self.assertFalse(rm.skip_day())

        rm.add_coins(1)
        self.assertTrue(rm.can_skip_day())

    def test_skip_day_mid_battle_transitions_and_settles_bill(self):
        rm = RoundManager()
        rm.start_playing()
        rm.register_kill()
        rm.register_kill()
        rm.add_coins(rm.bill + 25)

        self.assertTrue(rm.skip_day())
        self.assertEqual(rm.state, "DAY_ENDING")
        self.assertEqual(rm.time_left, 0.0)
        self.assertEqual(rm.combo, 0)

        rm.settle_day()
        self.assertEqual(rm.state, "ROUND_END")
        self.assertEqual(rm.total_coins, 25)

    def test_skip_day_available_at_dawn_with_banked_gold(self):
        rm = RoundManager()
        rm.load_progress(round_number=3, total_coins=500)
        self.assertEqual(rm.state, "INTRO")
        self.assertTrue(rm.can_skip_day())

        expected_remaining = 500 - rm.bill
        self.assertTrue(rm.skip_day())
        self.assertEqual(rm.state, "DAY_ENDING")
        rm.settle_day()
        self.assertEqual(rm.state, "ROUND_END")
        self.assertEqual(rm.total_coins, expected_remaining)

    def test_load_progress_and_skill_tree_restore_stats(self):
        tree = _make_headless_skill_tree()
        base_dmg = tree.get_damage()
        applied = tree.set_bought_ids(["s_root", "s_dmg1", "k_root", "invalid_id"])
        self.assertEqual(applied, 3)
        self.assertEqual(tree.get_bought_ids(), ["k_root", "s_dmg1", "s_root"])
        self.assertGreater(tree.get_damage(), base_dmg)

        rm = RoundManager()
        dur = tree.get_round_duration(ROUND_DURATION)
        cdur = tree.get_combo_duration()
        rm.load_progress(round_number=5, total_coins=410, duration=dur, combo_duration=cdur)

        self.assertEqual(rm.round_number, 5)
        self.assertEqual(rm.total_coins, 410)
        self.assertEqual(rm.round_coins, 0)
        self.assertEqual(rm.duration, dur)
        self.assertEqual(rm.time_left, dur)
        self.assertEqual(rm.combo_duration, cdur)
        self.assertGreater(rm.bill, 0)
        self.assertGreaterEqual(cdur, BASE_COMBO_DURATION)


if __name__ == "__main__":
    unittest.main()
