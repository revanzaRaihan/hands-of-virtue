"""Unit and asset-integrity tests for the rare coin-bulging Shiny Slime."""

import json
import os
import random
import struct
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import statue as statue_mod
from settings import (
    ASSETS_DIR,
    SHINY_HP_MULT,
    SHINY_REWARD_MULT,
    SHINY_SLIME_CHANCE,
    SHINY_SPEED_MULT,
)
from statue import Statue, compute_slime_stats


class TestShinySlime(unittest.TestCase):
    def test_shiny_sprite_sheet_matches_base_slime_layout(self):
        base_meta_path = os.path.join(ASSETS_DIR, "slime_sheet.json")
        shiny_meta_path = os.path.join(ASSETS_DIR, "slime_shiny_sheet.json")
        shiny_png_path = os.path.join(ASSETS_DIR, "slime_shiny_sheet.png")

        self.assertTrue(os.path.exists(shiny_meta_path))
        self.assertTrue(os.path.exists(shiny_png_path))

        with open(base_meta_path, "r") as f:
            base_meta = json.load(f)
        with open(shiny_meta_path, "r") as f:
            shiny_meta = json.load(f)

        self.assertEqual(shiny_meta["image"], "slime_shiny_sheet.png")
        self.assertEqual(shiny_meta["frame_width"], base_meta["frame_width"])
        self.assertEqual(shiny_meta["frame_height"], base_meta["frame_height"])
        self.assertEqual(shiny_meta["frames_per_state"], base_meta["frames_per_state"])
        self.assertEqual(shiny_meta["animations"], base_meta["animations"])

        with open(shiny_png_path, "rb") as f:
            header = f.read(24)
        self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", header[16:24])
        self.assertEqual(w, shiny_meta["frame_width"] * shiny_meta["frames_per_state"])
        self.assertEqual(h, shiny_meta["frame_height"] * len(shiny_meta["animations"]))

    def test_compute_slime_stats_boosts_shiny_properly(self):
        for lvl in range(1, 11):
            hp_n, rew_n, spd_n = compute_slime_stats(lvl, is_shiny=False)
            hp_s, rew_s, spd_s = compute_slime_stats(lvl, is_shiny=True)
            self.assertEqual(hp_s, max(1, int(round(hp_n * SHINY_HP_MULT))))
            self.assertEqual(rew_s, max(1, int(round(rew_n * SHINY_REWARD_MULT))))
            self.assertAlmostEqual(spd_s, spd_n * SHINY_SPEED_MULT, places=5)
            self.assertGreater(hp_s, hp_n)
            self.assertGreater(rew_s, rew_n)
            self.assertGreater(spd_s, spd_n)

    def test_statue_variant_chance_radius_and_spawn_audio(self):
        rng_state = random.getstate()
        random.seed(2026)
        try:
            mob = Statue(radius=36)
            shiny_hits = 0
            trials = 500
            for _ in range(trials):
                mob.set_round(2)
                if mob.is_shiny:
                    shiny_hits += 1
                    self.assertEqual(mob.radius, 40)
                else:
                    self.assertEqual(mob.radius, 36)

            rate = shiny_hits / trials
            self.assertGreater(rate, SHINY_SLIME_CHANCE * 0.5)
            self.assertLess(rate, SHINY_SLIME_CHANCE * 1.75)

            # Force shiny and verify spawn chime fires once upon entering
            calls = []

            class DummyAudio:
                def play_shiny_spawn(self):
                    calls.append("spawn")

            orig_audio = statue_mod.audio
            orig_meta = Statue._anim_meta
            statue_mod.audio = DummyAudio()
            Statue._anim_meta = {"walk": {"frames": 8, "fps": 10, "loop": True}}
            try:
                mob.level = 1
                mob._apply_variant(is_shiny=True)
                mob.spawn_delay = 0.2
                mob.update(0.1)
                self.assertEqual(calls, [])
                mob.update(0.2)
                self.assertEqual(calls, [])
                mob.update(0.05)
                self.assertEqual(calls, ["spawn"])
                mob.update(0.05)
                self.assertEqual(calls, ["spawn"])
            finally:
                statue_mod.audio = orig_audio
                Statue._anim_meta = orig_meta
        finally:
            random.setstate(rng_state)


if __name__ == "__main__":
    unittest.main()
