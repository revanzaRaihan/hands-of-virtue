import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from hand import (
    DUAL_HAND_SPACING,
    PunchHand,
    compute_aim_basis,
    compute_parallel_flurry_pose,
)


class DualHandCursorTests(unittest.TestCase):
    def test_aim_basis_is_orthonormal_and_parallel_right(self):
        fx, fy, px, py, angle, dist = compute_aim_basis((100, 100), (100, 40))
        self.assertAlmostEqual(dist, 60.0, places=5)
        self.assertAlmostEqual(fx, 0.0, places=5)
        self.assertAlmostEqual(fy, -1.0, places=5)
        self.assertAlmostEqual(px, 1.0, places=5)
        self.assertAlmostEqual(py, 0.0, places=5)
        self.assertAlmostEqual(angle, 0.0, places=5)

        fx2, fy2, px2, py2, angle2, _ = compute_aim_basis((100, 100), (220, 100))
        self.assertAlmostEqual(fx2, 1.0, places=5)
        self.assertAlmostEqual(fy2, 0.0, places=5)
        self.assertAlmostEqual(px2, 0.0, places=5)
        self.assertAlmostEqual(py2, 1.0, places=5)
        self.assertAlmostEqual(angle2, -90.0, places=5)

        # Diagonal orthogonality check
        fx3, fy3, px3, py3, _, _ = compute_aim_basis((50, 50), (140, 110))
        self.assertAlmostEqual(math.hypot(fx3, fy3), 1.0, places=5)
        self.assertAlmostEqual(math.hypot(px3, py3), 1.0, places=5)
        self.assertAlmostEqual(fx3 * px3 + fy3 * py3, 0.0, places=5)

    def test_single_hand_before_rapid_punch_unlocked(self):
        hand = PunchHand(headless=True)
        hand.set_mode("combat")
        hand.update(0.016, hovering_target=True, rapid_rate=0.0, rapid_holding=False)

        self.assertFalse(hand.is_dual_hands())
        poses = hand.get_render_poses((400, 300), (400, 200))
        self.assertEqual(len(poses), 1)
        self.assertEqual(poses[0]["side"], "single")

    def test_dual_parallel_hands_activate_when_rapid_punch_unlocked(self):
        hand = PunchHand(headless=True)
        hand.set_mode("combat")
        hand.update(0.016, hovering_target=False, rapid_rate=4.8, rapid_holding=False)

        self.assertTrue(hand.is_dual_hands())
        self.assertFalse(hand.is_rapid_flurry())

        poses = hand.get_render_poses((400, 300), (400, 180))
        self.assertEqual(len(poses), 2)
        left, right = poses[0], poses[1]
        self.assertEqual(left["side"], "left")
        self.assertEqual(right["side"], "right")
        # Both hands point at the exact same parallel angle
        self.assertAlmostEqual(left["angle"], right["angle"], places=5)
        # Symmetrically flanking the cursor perpendicular to straight-up aim
        self.assertAlmostEqual(left["center"][0], 400.0 - DUAL_HAND_SPACING, places=4)
        self.assertAlmostEqual(right["center"][0], 400.0 + DUAL_HAND_SPACING, places=4)
        self.assertAlmostEqual(left["center"][1], right["center"][1], places=4)

    def test_rapid_hold_punches_both_hands_repeatedly_in_parallel(self):
        hand = PunchHand(headless=True)
        hand.set_mode("combat")

        # Hold LMB long enough for flurry_blend to reach full intensity
        for _ in range(10):
            hand.update(0.016, hovering_target=True, rapid_rate=4.8, rapid_holding=True)

        self.assertTrue(hand.is_rapid_flurry())
        self.assertAlmostEqual(hand.flurry_blend, 1.0, places=3)

        # Sample across a full rapid flurry cycle and verify both hands alternate thrusting forward & chambering back
        left_thrusts = []
        right_thrusts = []
        left_frames = set()
        right_frames = set()
        for _ in range(30):
            hand.update(1.0 / 60.0, hovering_target=True, rapid_rate=4.8, rapid_holding=True)
            poses = hand.get_render_poses((500, 400), (620, 400))  # aiming right
            self.assertEqual(len(poses), 2)
            left, right = poses[0], poses[1]
            self.assertEqual(left["anim"], "punch")
            self.assertEqual(right["anim"], "punch")
            self.assertAlmostEqual(left["angle"], -90.0, places=4)
            self.assertAlmostEqual(right["angle"], -90.0, places=4)
            # Left stays above cursor Y, right stays below cursor Y (parallel tracks aiming right)
            self.assertLess(left["center"][1], 400.0)
            self.assertGreater(right["center"][1], 400.0)
            left_thrusts.append(left["thrust"])
            right_thrusts.append(right["thrust"])
            left_frames.add(left["frame_idx"])
            right_frames.add(right["frame_idx"])

        # Both hands repeatedly extend forward and pull back, hitting impact frame 1 and windup frame 0
        self.assertGreater(max(left_thrusts), 0.75)
        self.assertLess(min(left_thrusts), -0.15)
        self.assertGreater(max(right_thrusts), 0.75)
        self.assertLess(min(right_thrusts), -0.15)
        self.assertEqual(left_frames, {0, 1})
        self.assertEqual(right_frames, {0, 1})

    def test_single_clicks_with_rapid_unlocked_alternate_fists_and_ui_mode_resets(self):
        hand = PunchHand(headless=True)
        hand.set_mode("combat")
        hand.update(0.016, rapid_rate=4.8, rapid_holding=False)

        hand.punch(rapid_rate=4.8)
        self.assertTrue(hand.dual_active[0])
        self.assertFalse(hand.dual_active[1])

        hand.punch(rapid_rate=4.8)
        self.assertTrue(hand.dual_active[0])
        self.assertTrue(hand.dual_active[1])

        # Switching to UI mode cleanly disables dual hands and flurry
        hand.set_mode("ui")
        self.assertFalse(hand.is_dual_hands())
        self.assertFalse(hand.is_rapid_flurry())
        self.assertEqual(hand.dual_active, [False, False])

    def test_parallel_flurry_pose_curve_bounds(self):
        peak = compute_parallel_flurry_pose(0.24)
        chamber = compute_parallel_flurry_pose(0.0)
        self.assertAlmostEqual(peak["thrust"], 1.0, places=4)
        self.assertEqual(peak["frame_idx"], 1)
        self.assertGreater(peak["afterimage_alpha"], 0)
        self.assertAlmostEqual(chamber["thrust"], -0.35, places=4)
        self.assertEqual(chamber["frame_idx"], 0)
        self.assertEqual(chamber["afterimage_alpha"], 0)


if __name__ == "__main__":
    unittest.main()
