"""Unit and headless rendering tests for Day 3 Vessel Cutscene, The Merged Elite, and Fourth-Wall attacks."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pygame
from hand import PunchHand
from merged_encounter import (
    DAY3_TRIGGER_ELAPSED,
    HEAVY_GRAB_MAX_DUR,
    HEAVY_TELEGRAPH_DUR,
    LIGHT_HIT_TIME_PENALTY,
    LIGHT_TELEGRAPH_DUR,
    STAGGER_DAMAGE_MULT,
    Day3EncounterController,
    Day3VesselCutscene,
    MergedElite,
    compute_camera_crop,
    compute_merged_stats,
    should_trigger_day3_vessel,
)
from round_manager import RoundManager
from settings import ASSETS_DIR, HEIGHT, WIDTH


class TestMergedEncounter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((WIDTH, HEIGHT))

    def test_all_forged_assets_exist(self):
        required = [
            "girl_vessel_sheet.png",
            "girl_vessel_sheet.json",
            "merged_elite_sheet.png",
            "merged_elite_sheet.json",
            "merged_arm_heavy.png",
            "merged_swipe_light.png",
            "screen_crack_overlay.png",
        ]
        for fname in required:
            path = os.path.join(ASSETS_DIR, fname)
            self.assertTrue(os.path.exists(path), f"Missing forged asset: {fname}")
            self.assertGreater(os.path.getsize(path), 100)

    def test_day3_20s_trigger_rules(self):
        self.assertFalse(should_trigger_day3_vessel(1, 25.0, False))
        self.assertFalse(should_trigger_day3_vessel(2, 30.0, False))
        self.assertFalse(should_trigger_day3_vessel(3, 19.95, False))
        self.assertTrue(should_trigger_day3_vessel(3, DAY3_TRIGGER_ELAPSED, False))
        self.assertTrue(should_trigger_day3_vessel(3, 25.0, False))
        self.assertFalse(should_trigger_day3_vessel(3, 25.0, True))
        self.assertFalse(should_trigger_day3_vessel(4, 25.0, False))

    def test_day3_cutscene_progresses_and_absorbs_swarm_into_vessel(self):
        cs = Day3VesselCutscene(headless=True)
        cs.start()
        self.assertTrue(cs.active)
        self.assertEqual(cs.phase, "STAGGER_WALK")
        # Girl must emerge from inside the left forest border, not open grass
        self.assertLessEqual(cs.girl_x, 20.0)
        # Every approaching slime must originate inside the forest canopy perimeter
        for sl in cs.swarm_slimes:
            in_forest = (
                sl["sx"] <= 20.0
                or sl["sx"] >= WIDTH - 20.0
                or sl["sy"] <= 20.0
                or sl["sy"] >= HEIGHT - 20.0
            )
            self.assertTrue(in_forest, f"Slime should originate inside forest border, got ({sl['sx']}, {sl['sy']})")

        seen_phases = {cs.phase}
        spawned = False
        finished = False
        elapsed = 0.0
        max_zoom = 1.0
        min_cam_x = WIDTH
        max_cam_x = 0.0
        for _ in range(500):
            evt = cs.update(0.05)
            elapsed += 0.05
            seen_phases.add(cs.phase)
            z, fx, _fy = cs.get_camera_state()
            max_zoom = max(max_zoom, z)
            if cs.active:
                min_cam_x = min(min_cam_x, fx)
                max_cam_x = max(max_cam_x, fx)
            if evt == "SPAWN_MERGED":
                spawned = True
            if evt == "DONE":
                finished = True
                break

        self.assertTrue(spawned, "Cutscene should emit SPAWN_MERGED on EMERGE")
        self.assertTrue(finished, "Cutscene should emit DONE after EMERGE")
        self.assertGreaterEqual(elapsed, 14.0, "Cinematic cutscene should play slowly")
        self.assertGreaterEqual(max_zoom, 1.45, "Camera should dolly in for dramatic close-up")
        self.assertGreater(max_cam_x - min_cam_x, 80.0, "Camera should pan smoothly across the clearing")
        self.assertEqual(cs.get_camera_state()[0], 1.0, "Camera should reset to 1.0x after DONE")
        for expected in ("STAGGER_WALK", "COLLAPSE", "STICK_LEGS", "STICK_TORSO", "STICK_HEAD", "EMERGE", "DONE"):
            self.assertIn(expected, seen_phases)
        self.assertTrue(all(sl["absorbed"] for sl in cs.swarm_slimes))
        self.assertTrue(all(sl["rustled"] for sl in cs.swarm_slimes), "Every slime should cross & rustle the forest treeline")

    def test_camera_crop_clamps_cleanly_within_viewport(self):
        self.assertEqual(compute_camera_crop(1280, 720, 1.0), (0, 0, 1280, 720))
        cx, cy, cw, ch = compute_camera_crop(1280, 720, 1.5, focus_x=0, focus_y=0)
        self.assertEqual((cx, cy), (0, 0))
        self.assertLess(cw, 1280)
        self.assertLess(ch, 720)
        cx2, cy2, cw2, ch2 = compute_camera_crop(1280, 720, 1.5, focus_x=1280, focus_y=720)
        self.assertEqual(cx2 + cw2, 1280)
        self.assertEqual(cy2 + ch2, 720)

    def test_light_attack_right_click_block_staggers_and_boosts_damage(self):
        rm = RoundManager()
        rm.load_progress(3, 100)
        rm.start_playing()
        rm.time_left = rm.duration - 22.0

        ctrl = Day3EncounterController(headless=True)
        ctrl.triggered_this_day = True
        merged = MergedElite(level=3, headless=True)
        ctrl.merged = merged
        mobs = [merged]
        hand = PunchHand(headless=True)
        hand.set_mode("combat")

        merged.start_light_attack()
        self.assertEqual(merged.attack_phase, "LIGHT_TELEGRAPH")

        # Advance right into LIGHT_STRIKE while right-click blocking
        ctrl.trigger_right_click_block()
        time_before = rm.time_left
        steps = int((LIGHT_TELEGRAPH_DUR + 0.12) / 0.04)
        for _ in range(steps):
            ctrl.update(0.04, rm, mobs, right_mouse_held=True, hand=hand)

        self.assertTrue(merged.is_staggered(), "Blocking light slash should stagger The Merged")
        self.assertEqual(rm.time_left, time_before, "Blocked attack should not drain timer")
        self.assertGreater(hand.block_parry_timer, 0.0)

        # Verify bonus damage while staggered
        hp_before = merged.hp
        merged.take_damage(10)
        expected_dmg = int(round(10 * STAGGER_DAMAGE_MULT))
        self.assertEqual(hp_before - merged.hp, expected_dmg)

    def test_light_attack_unblocked_hits_screen_and_penalizes(self):
        rm = RoundManager()
        rm.load_progress(3, 100)
        rm.start_playing()
        rm.register_kill()
        rm.register_kill()
        rm.time_left = 30.0

        ctrl = Day3EncounterController(headless=True)
        ctrl.triggered_this_day = True
        merged = MergedElite(level=3, headless=True)
        ctrl.merged = merged
        mobs = [merged]
        hand = PunchHand(headless=True)
        hand.set_mode("combat")

        merged.start_light_attack()
        for _ in range(40):
            ctrl.update(0.04, rm, mobs, right_mouse_held=False, hand=hand)

        self.assertLessEqual(rm.time_left, 30.0 - LIGHT_HIT_TIME_PENALTY + 0.01)
        self.assertEqual(rm.combo, 0)
        self.assertGreater(ctrl.crack_alpha, 0.0)
        self.assertTrue(hand.is_stunned())

    def test_heavy_fourth_wall_arm_grab_defy_by_spam_clicking(self):
        rm = RoundManager()
        rm.load_progress(3, 100)
        rm.start_playing()

        ctrl = Day3EncounterController(headless=True)
        ctrl.triggered_this_day = True
        merged = MergedElite(level=3, headless=True)
        ctrl.merged = merged
        mobs = [merged]

        merged.start_heavy_attack()
        steps = int((HEAVY_TELEGRAPH_DUR + 0.08) / 0.04)
        for _ in range(steps):
            ctrl.update(0.04, rm, mobs)

        self.assertTrue(ctrl.is_grabbing_screen(), "Merged should be gripping the screen")
        self.assertGreater(ctrl.crack_alpha, 0.0)

        hp_before = merged.hp
        # Spam left clicks to defy & break free
        clicks = 0
        while ctrl.is_grabbing_screen() and clicks < 20:
            consumed = ctrl.handle_left_click((WIDTH // 2, HEIGHT // 2))
            self.assertTrue(consumed)
            clicks += 1

        self.assertFalse(ctrl.is_grabbing_screen(), "Spam clicking should break free from grab")
        self.assertEqual(merged.grab_outcome, "DEFIED")
        self.assertLess(merged.hp, hp_before, "Defying grab should deal recoil damage")

        # Finish release transition -> should enter STAGGER
        for _ in range(20):
            ctrl.update(0.05, rm, mobs)
        self.assertTrue(merged.is_staggered())

    def test_heavy_grab_timeout_crushes_screen(self):
        rm = RoundManager()
        rm.load_progress(3, 100)
        rm.start_playing()
        rm.time_left = 30.0

        ctrl = Day3EncounterController(headless=True)
        ctrl.triggered_this_day = True
        merged = MergedElite(level=3, headless=True)
        ctrl.merged = merged
        mobs = [merged]
        hand = PunchHand(headless=True)
        hand.set_mode("combat")

        merged.start_heavy_attack()
        total_t = HEAVY_TELEGRAPH_DUR + HEAVY_GRAB_MAX_DUR + 0.3
        for _ in range(int(total_t / 0.05) + 2):
            ctrl.update(0.05, rm, mobs, hand=hand)

        self.assertEqual(merged.grab_outcome, "CRUSHED")
        self.assertLess(rm.time_left, 30.0)
        self.assertTrue(hand.is_stunned())

    def test_rendering_all_states_without_error(self):
        surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        rm = RoundManager()
        rm.load_progress(3, 100)
        rm.start_playing()

        ctrl = Day3EncounterController(headless=False)
        ctrl.cutscene.start()
        ctrl.cutscene.phase = "STICK_TORSO"
        ctrl.cutscene._set_anim("curled_torso")
        ctrl.draw_world_layer(surface)
        ctrl.draw_fourth_wall_overlay(surface)

        merged = MergedElite(level=3, headless=False)
        ctrl.cutscene.active = False
        ctrl.merged = merged
        ctrl.intro_banner_timer = 1.5
        merged.draw(surface)

        merged.start_light_attack()
        merged.draw(surface)
        ctrl.draw_fourth_wall_overlay(surface)

        merged.attack_phase = "HEAVY_GRAB"
        merged.grab_intensity = 1.0
        merged.defy_progress = 0.55
        ctrl.crack_alpha = 230.0
        merged.draw(surface)
        ctrl.draw_fourth_wall_overlay(surface)

        hand = PunchHand(headless=False)
        hand.set_mode("combat")
        hand.set_blocking(True)
        hand.update(0.1)
        hand.draw(surface, (WIDTH // 2, HEIGHT // 2), (WIDTH // 2, HEIGHT // 2 - 100))

        hp, rew, spd = compute_merged_stats(3)
        self.assertGreater(hp, 40)
        self.assertGreater(rew, 20)
        self.assertGreater(spd, 0.0)


if __name__ == "__main__":
    unittest.main()
