"""Unit and asset-integrity tests for Hands of Virtue's sound design system."""

import array
import math
import os
import shutil
import subprocess
import sys
import unittest
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import audio as audio_mod
from audio import AudioManager, SFX_REGISTRY, BGM_REGISTRY
from round_manager import RoundManager
from settings import AUDIO_DIR


class FakeSound:
    def __init__(self, path):
        self.path = path
        self.volume = 1.0
        self.play_count = 0

    def set_volume(self, v):
        self.volume = v

    def play(self):
        self.play_count += 1


class FakeMusic:
    def __init__(self):
        self.loaded = None
        self.playing = False
        self.loops = None
        self.volume = 1.0
        self.history = []

    def load(self, path):
        self.loaded = path
        self.history.append(("load", os.path.basename(path)))

    def play(self, loops=0):
        self.playing = True
        self.loops = loops
        self.history.append(("play", loops))

    def stop(self):
        self.playing = False
        self.history.append(("stop",))

    def set_volume(self, v):
        self.volume = v


class FakeMixer:
    def __init__(self, fail_init=False):
        self.fail_init = fail_init
        self.initialized = False
        self.num_channels = 8
        self.pre_init_args = None
        self.music = FakeMusic()
        self.loaded_sounds = {}

    def pre_init(self, *args):
        self.pre_init_args = args

    def get_init(self):
        return self.initialized

    def init(self, **kwargs):
        if self.fail_init:
            raise RuntimeError("No audio device")
        self.initialized = True

    def set_num_channels(self, n):
        self.num_channels = n

    def Sound(self, path):
        snd = FakeSound(path)
        self.loaded_sounds[os.path.basename(path)] = snd
        return snd


class TestAudioAssets(unittest.TestCase):
    def test_all_registered_sfx_exist_and_are_valid_wav(self):
        self.assertTrue(os.path.isdir(AUDIO_DIR), "assets/audio directory missing")
        for key, (filenames, base_vol, cd) in SFX_REGISTRY.items():
            self.assertGreater(len(filenames), 0, f"{key} has no files")
            self.assertGreater(base_vol, 0.0)
            self.assertGreaterEqual(cd, 0.0)
            for fname in filenames:
                path = os.path.join(AUDIO_DIR, f"{fname}.wav")
                self.assertTrue(os.path.exists(path), f"Missing SFX file: {path}")
                with wave.open(path, "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), 44100)
                    n_frames = wf.getnframes()
                    self.assertGreater(n_frames, 1000, f"SFX too short: {fname}")
                    raw = wf.readframes(n_frames)
                samples = array.array("h")
                samples.frombytes(raw)
                rms = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32767.0
                self.assertGreater(rms, 0.01, f"SFX nearly silent: {fname}")

    def test_all_registered_bgm_exist_and_decode(self):
        ffprobe = shutil.which("ffprobe")
        for key, base in BGM_REGISTRY.items():
            ogg_path = os.path.join(AUDIO_DIR, f"{base}.ogg")
            wav_path = os.path.join(AUDIO_DIR, f"{base}.wav")
            path = ogg_path if os.path.exists(ogg_path) else wav_path
            self.assertTrue(os.path.exists(path), f"Missing BGM track for {key}: {base}")
            self.assertGreater(os.path.getsize(path), 50_000, f"BGM file suspiciously small: {path}")
            if ffprobe and path.endswith(".ogg"):
                res = subprocess.run(
                    [
                        ffprobe, "-v", "error",
                        "-show_entries", "stream=channels,sample_rate,duration",
                        "-of", "default=noprint_wrappers=1:nokey=1",
                        path,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                lines = [ln.strip() for ln in res.stdout.strip().splitlines() if ln.strip()]
                self.assertGreaterEqual(len(lines), 3)
                self.assertEqual(lines[0], "44100")
                self.assertEqual(lines[1], "2")
                self.assertGreater(float(lines[2]), 20.0)


class TestAudioManager(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.mixer = FakeMixer()
        self.mgr = AudioManager(
            audio_dir=AUDIO_DIR,
            mixer_module=self.mixer,
            clock_fn=lambda: self.now,
        )
        self.mgr.pre_init()
        self.assertTrue(self.mgr.init())

    def test_pre_init_and_channels(self):
        self.assertEqual(self.mixer.pre_init_args, (44100, -16, 2, 512))
        self.assertEqual(self.mixer.num_channels, 32)
        self.assertEqual(len(self.mgr._sounds), len(SFX_REGISTRY))

    def test_headless_failure_gracefully_disables(self):
        broken = AudioManager(audio_dir=AUDIO_DIR, mixer_module=FakeMixer(fail_init=True))
        self.assertFalse(broken.init())
        self.assertFalse(broken.enabled)
        self.assertFalse(broken.play_click())
        self.assertFalse(broken.play_bgm("title"))
        broken.update(0.1)  # Must not raise

    def test_cooldown_throttling_and_variant_rotation(self):
        self.assertTrue(self.mgr.play_punch_hit())
        # Immediately within 30ms cooldown -> suppressed
        self.now += 0.01
        self.assertFalse(self.mgr.play_punch_hit())
        # Past cooldown -> plays a different variant
        first_var = self.mgr._last_variant["punch_hit"]
        self.now += 0.05
        self.assertTrue(self.mgr.play_punch_hit())
        second_var = self.mgr._last_variant["punch_hit"]
        self.assertNotEqual(first_var, second_var)

    def test_combo_and_coin_and_timer_helpers(self):
        self.assertTrue(self.mgr.play_slime_kill(combo=1))
        self.assertEqual(self.mixer.loaded_sounds["combo_0.wav"].play_count, 0)

        self.now += 0.1
        self.assertTrue(self.mgr.play_slime_kill(combo=2))
        self.assertEqual(self.mixer.loaded_sounds["combo_0.wav"].play_count, 1)

        self.now += 0.1
        self.assertTrue(self.mgr.play_slime_kill(combo=12))
        self.assertEqual(self.mixer.loaded_sounds["combo_7.wav"].play_count, 1)

        self.assertTrue(self.mgr.play_coin_collect("gold"))
        self.assertEqual(self.mixer.loaded_sounds["coin_gold.wav"].play_count, 1)

        self.assertTrue(self.mgr.play_timer_tick(8))
        self.assertEqual(self.mixer.loaded_sounds["timer_tick.wav"].play_count, 1)
        self.assertTrue(self.mgr.play_timer_tick(3))
        self.assertEqual(self.mixer.loaded_sounds["timer_urgent.wav"].play_count, 1)

    def test_bgm_crossfade_and_ducking_and_mute(self):
        self.mgr.play_bgm("title", fade_sec=0.5)
        self.assertEqual(self.mgr.current_bgm, "title")
        self.assertTrue(self.mixer.music.playing)
        self.assertEqual(self.mixer.music.loops, -1)

        # Fade in completes
        for _ in range(10):
            self.mgr.update(0.1)
        self.assertAlmostEqual(self.mgr._bgm_fade_level, 1.0, places=3)

        # Switch to battle -> fades out title, then loads & fades in battle
        self.mgr.play_bgm("battle", fade_sec=0.4)
        self.assertEqual(self.mgr._bgm_fade_state, "FADING_OUT")
        for _ in range(10):
            self.mgr.update(0.1)
        self.assertEqual(self.mgr.current_bgm, "battle")
        self.assertAlmostEqual(self.mgr._bgm_fade_level, 1.0, places=3)

        # Mute & unmute
        self.mgr.toggle_mute()
        self.assertEqual(self.mixer.music.volume, 0.0)
        self.assertFalse(self.mgr.play_click())
        self.mgr.toggle_mute()
        self.assertGreater(self.mixer.music.volume, 0.0)

        # Master volume adjustment
        v_before = self.mgr.master_volume
        self.mgr.adjust_master_volume(-0.2)
        self.assertAlmostEqual(self.mgr.master_volume, v_before - 0.2, places=2)


class TestRoundManagerAudioHooks(unittest.TestCase):
    def test_round_manager_fires_timer_combo_and_settlement_cues(self):
        now = [100.0]
        mixer = FakeMixer()
        test_audio = AudioManager(audio_dir=AUDIO_DIR, mixer_module=mixer, clock_fn=lambda: now[0])
        test_audio.init()

        orig = audio_mod.audio
        import round_manager as rm_mod
        rm_mod.audio = test_audio
        try:
            rm = RoundManager()
            rm.start_playing()
            rm.register_kill()
            rm.register_kill()  # combo = 2

            # Expire combo
            now[0] += 1.0
            rm.update(3.5)
            self.assertEqual(mixer.loaded_sounds["combo_break.wav"].play_count, 1)

            # Fast forward to 9.5s left -> warning tick
            rm.time_left = 9.6
            now[0] += 1.0
            rm.update(0.2)
            self.assertEqual(mixer.loaded_sounds["timer_tick.wav"].play_count, 1)

            # Fast forward to 2.5s left -> urgent tick
            rm.time_left = 2.6
            now[0] += 1.0
            rm.update(0.2)
            self.assertEqual(mixer.loaded_sounds["timer_urgent.wav"].play_count, 1)

            # End day -> day_end_bell
            rm.time_left = 0.1
            now[0] += 1.0
            rm.update(0.2)
            self.assertEqual(rm.state, "DAY_ENDING")
            self.assertEqual(mixer.loaded_sounds["day_end_bell.wav"].play_count, 1)

            # Settle paid -> bill_paid
            rm.round_coins = rm.bill + 10
            now[0] += 1.0
            rm.settle_day()
            self.assertEqual(rm.state, "ROUND_END")
            self.assertEqual(mixer.loaded_sounds["bill_paid.wav"].play_count, 1)

            # Next round and settle failed -> bill_failed
            rm.next_round()
            rm.total_coins = 0
            rm.round_coins = 0
            now[0] += 1.0
            rm.settle_day()
            self.assertEqual(rm.state, "GAME_OVER")
            self.assertEqual(mixer.loaded_sounds["bill_failed.wav"].play_count, 1)
        finally:
            rm_mod.audio = orig


if __name__ == "__main__":
    unittest.main()
