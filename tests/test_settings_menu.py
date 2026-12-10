"""Unit tests for UserSettings persistence, validation, and audio/shake bindings."""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from audio import AudioManager
from settings import AUDIO_DIR, MASTER_VOLUME, BGM_VOLUME, SFX_VOLUME
from settings_menu import UserSettings, _clamp01
from test_audio_system import FakeMixer


class TestUserSettings(unittest.TestCase):
    def test_clamp_handles_out_of_range_and_bad_values(self):
        self.assertEqual(_clamp01(-0.5), 0.0)
        self.assertEqual(_clamp01(1.8), 1.0)
        self.assertEqual(_clamp01(0.456), 0.46)
        self.assertEqual(_clamp01("bad"), 0.0)
        self.assertEqual(_clamp01(float("nan")), 0.0)

    def test_save_load_and_reset_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "user_settings.json")
            cfg = UserSettings(path=path)
            self.assertAlmostEqual(cfg.master_volume, MASTER_VOLUME)
            self.assertAlmostEqual(cfg.bgm_volume, BGM_VOLUME)
            self.assertAlmostEqual(cfg.sfx_volume, SFX_VOLUME)
            self.assertFalse(cfg.muted)
            self.assertTrue(cfg.screen_shake)
            self.assertFalse(cfg.fullscreen)

            cfg.master_volume = 0.6
            cfg.bgm_volume = 0.25
            cfg.sfx_volume = 0.9
            cfg.muted = True
            cfg.screen_shake = False
            cfg.fullscreen = True
            self.assertTrue(cfg.save())

            reloaded = UserSettings(path=path)
            self.assertTrue(reloaded.load())
            self.assertEqual(reloaded.master_volume, 0.6)
            self.assertEqual(reloaded.bgm_volume, 0.25)
            self.assertEqual(reloaded.sfx_volume, 0.9)
            self.assertTrue(reloaded.muted)
            self.assertFalse(reloaded.screen_shake)
            self.assertTrue(reloaded.fullscreen)

            reloaded.reset_defaults(save=True)
            self.assertAlmostEqual(reloaded.master_volume, MASTER_VOLUME)
            self.assertFalse(reloaded.muted)
            self.assertTrue(reloaded.screen_shake)
            self.assertFalse(reloaded.fullscreen)

    def test_corrupt_json_falls_back_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{not valid json")
            cfg = UserSettings(path=path)
            self.assertFalse(cfg.load())
            self.assertAlmostEqual(cfg.master_volume, MASTER_VOLUME)

    def test_apply_and_sync_with_audio_manager(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "user_settings.json")
            mixer = FakeMixer()
            mgr = AudioManager(audio_dir=AUDIO_DIR, mixer_module=mixer)
            mgr.init()

            cfg = UserSettings(path=path)
            cfg.master_volume = 0.5
            cfg.bgm_volume = 0.8
            cfg.sfx_volume = 0.4
            cfg.muted = False
            cfg.apply_to_audio(mgr)

            self.assertEqual(mgr.master_volume, 0.5)
            self.assertEqual(mgr.bgm_volume, 0.8)
            self.assertEqual(mgr.sfx_volume, 0.4)
            self.assertAlmostEqual(mixer.music.volume, 0.4, places=3)

            mgr.toggle_mute()
            self.assertEqual(mixer.music.volume, 0.0)
            cfg.sync_from_audio(mgr, save=True)
            self.assertTrue(cfg.muted)

            with open(path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertTrue(saved["muted"])


if __name__ == "__main__":
    unittest.main()
