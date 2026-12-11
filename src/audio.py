"""Centralized sound effects and background music manager for Hands of Virtue."""

import os
import random
import time

try:
    import pygame
except ImportError:  # Allows headless unit testing without pygame installed
    pygame = None

from settings import AUDIO_DIR, MASTER_VOLUME, BGM_VOLUME, SFX_VOLUME


# Logical SFX name -> (base filename or list of variant filenames, base volume, min cooldown sec)
SFX_REGISTRY = {
    # UI & Menus
    "ui_hover": (["ui_hover"], 0.42, 0.045),
    "ui_click": (["ui_click"], 0.62, 0.03),
    "ui_confirm": (["ui_confirm"], 0.72, 0.05),
    "ui_back": (["ui_back"], 0.60, 0.05),
    "ui_deny": (["ui_deny"], 0.65, 0.08),
    "start_game": (["start_game"], 0.82, 0.2),

    # Parchment, Scrolls & Guild Tome
    "paper_slide": (["paper_slide"], 0.68, 0.08),
    "paper_grip": (["paper_grip"], 0.62, 0.08),
    "paper_dismiss": (["paper_dismiss"], 0.68, 0.08),
    "page_flip": (["page_flip"], 0.74, 0.08),
    "scroll_open": (["scroll_open"], 0.66, 0.08),
    "scroll_close": (["scroll_close"], 0.62, 0.08),
    "tome_open": (["tome_open"], 0.78, 0.12),
    "tome_close": (["tome_close"], 0.76, 0.12),
    "node_select": (["node_select"], 0.66, 0.04),
    "upgrade_buy": (["upgrade_buy"], 0.82, 0.06),
    "upgrade_keystone": (["upgrade_keystone"], 0.90, 0.10),

    # Round Intro Countdown
    "countdown_0": (["countdown_0"], 0.76, 0.05),
    "countdown_1": (["countdown_1"], 0.78, 0.05),
    "countdown_2": (["countdown_2"], 0.82, 0.05),
    "countdown_go": (["countdown_go"], 0.88, 0.10),

    # Combat Punches & Slime Impacts
    "punch_whiff": (["punch_whiff_0", "punch_whiff_1", "punch_whiff_2"], 0.56, 0.04),
    "punch_hit": (["punch_hit_0", "punch_hit_1", "punch_hit_2", "punch_hit_3"], 0.82, 0.03),
    "punch_crit": (["punch_crit_0", "punch_crit_1"], 0.92, 0.04),
    "punch_splash": (["punch_splash"], 0.64, 0.06),
    "slime_kill": (["slime_kill_0", "slime_kill_1", "slime_kill_2"], 0.84, 0.04),

    # Combos
    "combo_0": (["combo_0"], 0.62, 0.04),
    "combo_1": (["combo_1"], 0.64, 0.04),
    "combo_2": (["combo_2"], 0.66, 0.04),
    "combo_3": (["combo_3"], 0.68, 0.04),
    "combo_4": (["combo_4"], 0.70, 0.04),
    "combo_5": (["combo_5"], 0.72, 0.04),
    "combo_6": (["combo_6"], 0.75, 0.04),
    "combo_7": (["combo_7"], 0.78, 0.04),
    "combo_break": (["combo_break"], 0.52, 0.10),

    # Coins & Loot
    "coin_bounce": (["coin_bounce_0", "coin_bounce_1"], 0.34, 0.05),
    "coin_bronze": (["coin_bronze"], 0.50, 0.035),
    "coin_silver": (["coin_silver"], 0.56, 0.035),
    "coin_gold": (["coin_gold"], 0.66, 0.035),

    # Timer, Day End, Dawn, & Settlement
    "timer_tick": (["timer_tick"], 0.56, 0.15),
    "timer_urgent": (["timer_urgent"], 0.74, 0.15),
    "day_end_bell": (["day_end_bell"], 0.84, 0.20),
    "bill_paid": (["bill_paid"], 0.82, 0.20),
    "bill_failed": (["bill_failed"], 0.84, 0.20),
    "dawn_chime": (["dawn_chime"], 0.74, 0.30),

    # Lady Dialogue & Eviction Cutscene
    "lady_talk": (["lady_talk_0", "lady_talk_1", "lady_talk_2", "lady_talk_3"], 0.42, 0.06),
    "lady_sad": (["lady_sad_0", "lady_sad_1", "lady_sad_2", "lady_sad_3"], 0.38, 0.075),
    "footstep": (["footstep_0", "footstep_1"], 0.48, 0.14),
    "door_close": (["door_close"], 0.80, 0.20),

    # Day 3 The Merged Elite & Fourth-Wall Screen Attacks
    "merged_emerge": (["merged_emerge"], 0.90, 0.25),
    "merged_grab": (["merged_grab"], 0.92, 0.12),
    "merged_slash": (["merged_slash"], 0.86, 0.08),
    "merged_block": (["merged_block"], 0.90, 0.08),
    "merged_defy": (["merged_defy"], 0.94, 0.12),
}

BGM_REGISTRY = {
    "title": "bgm_title",
    "battle": "bgm_battle",
    "guild": "bgm_guild",
    "gameover": "bgm_gameover",
}


class AudioManager:
    def __init__(self, audio_dir=AUDIO_DIR, mixer_module=None, clock_fn=None):
        self.audio_dir = audio_dir
        self._mixer_override = mixer_module
        self._clock_fn = clock_fn or time.monotonic

        self.enabled = False
        self.initialized = False

        self.master_volume = float(MASTER_VOLUME)
        self.bgm_volume = float(BGM_VOLUME)
        self.sfx_volume = float(SFX_VOLUME)
        self.muted = False
        self.bgm_muted = False

        self._sounds = {}        # name -> list[Sound]
        self._last_variant = {}  # name -> int
        self._last_played = {}   # name -> timestamp

        # Non-blocking BGM crossfade state machine
        self.current_bgm = None
        self._pending_bgm = None
        self._bgm_fade_state = "IDLE"  # IDLE, FADING_OUT, FADING_IN
        self._bgm_fade_level = 1.0
        self._bgm_fade_speed = 2.0
        self._bgm_duck = 1.0
        self._bgm_target_duck = 1.0

    def _get_mixer(self):
        if self._mixer_override is not None:
            return self._mixer_override
        if pygame is not None:
            return pygame.mixer
        return None

    def pre_init(self):
        """Call before pygame.init() for crisp low-latency audio."""
        mixer = self._get_mixer()
        if mixer is None:
            return
        try:
            mixer.pre_init(44100, -16, 2, 512)
        except Exception:
            pass

    def init(self):
        """Initialize mixer and preload all SFX into memory."""
        if self.initialized:
            return self.enabled
        self.initialized = True
        mixer = self._get_mixer()
        if mixer is None:
            self.enabled = False
            return False

        try:
            if not mixer.get_init():
                mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            mixer.set_num_channels(32)
            self.enabled = True
        except Exception:
            self.enabled = False
            return False

        self._load_all_sfx(mixer)
        self._apply_bgm_volume()
        return True

    def _load_all_sfx(self, mixer):
        self._sounds.clear()
        for name, (filenames, _, _) in SFX_REGISTRY.items():
            loaded = []
            for fname in filenames:
                path = os.path.join(self.audio_dir, f"{fname}.wav")
                if os.path.exists(path):
                    try:
                        loaded.append(mixer.Sound(path))
                    except Exception:
                        pass
            if loaded:
                self._sounds[name] = loaded

    def resolve_bgm_path(self, track_name):
        base = BGM_REGISTRY.get(track_name)
        if not base:
            return None
        for ext in (".ogg", ".wav"):
            path = os.path.join(self.audio_dir, f"{base}{ext}")
            if os.path.exists(path):
                return path
        return None

    # ------------------------------------------------------------------
    # Volume & Mute Controls
    # ------------------------------------------------------------------

    def effective_sfx_volume(self, base_vol=1.0, scale=1.0):
        if self.muted:
            return 0.0
        return max(0.0, min(1.0, self.master_volume * self.sfx_volume * base_vol * scale))

    def effective_bgm_volume(self):
        if self.muted or self.bgm_muted:
            return 0.0
        return max(
            0.0,
            min(1.0, self.master_volume * self.bgm_volume * self._bgm_fade_level * self._bgm_duck),
        )

    def _apply_bgm_volume(self):
        if not self.enabled:
            return
        mixer = self._get_mixer()
        if mixer is None:
            return
        try:
            mixer.music.set_volume(self.effective_bgm_volume())
        except Exception:
            pass

    def toggle_mute(self):
        self.muted = not self.muted
        self._apply_bgm_volume()
        return self.muted

    def toggle_bgm_mute(self):
        self.bgm_muted = not self.bgm_muted
        self._apply_bgm_volume()
        return self.bgm_muted

    def set_master_volume(self, value):
        self.master_volume = max(0.0, min(1.0, round(float(value), 2)))
        if self.master_volume > 0.0 and self.muted:
            self.muted = False
        self._apply_bgm_volume()
        return self.master_volume

    def set_bgm_volume(self, value):
        self.bgm_volume = max(0.0, min(1.0, round(float(value), 2)))
        if self.bgm_volume > 0.0 and self.bgm_muted:
            self.bgm_muted = False
        self._apply_bgm_volume()
        return self.bgm_volume

    def set_sfx_volume(self, value):
        self.sfx_volume = max(0.0, min(1.0, round(float(value), 2)))
        return self.sfx_volume

    def set_muted(self, muted):
        self.muted = bool(muted)
        self._apply_bgm_volume()
        return self.muted

    def adjust_master_volume(self, delta):
        return self.set_master_volume(self.master_volume + delta)

    def set_bgm_duck(self, factor):
        self._bgm_target_duck = max(0.0, min(1.0, float(factor)))

    # ------------------------------------------------------------------
    # Background Music (Non-Blocking Crossfade)
    # ------------------------------------------------------------------

    def play_bgm(self, track_name, fade_sec=0.55):
        """Smoothly switch to a looping BGM track (or None to fade to silence)."""
        if track_name == self.current_bgm and self._pending_bgm is None:
            if self._bgm_fade_state == "FADING_OUT":
                self._bgm_fade_state = "FADING_IN"
            return True

        if track_name == self._pending_bgm and self._bgm_fade_state == "FADING_OUT":
            return True

        if not self.enabled:
            self.current_bgm = track_name
            return False

        fade_sec = max(0.05, float(fade_sec))
        self._bgm_fade_speed = 1.0 / fade_sec

        if self.current_bgm is None:
            self._start_bgm_now(track_name)
            return True

        self._pending_bgm = track_name
        self._bgm_fade_state = "FADING_OUT"
        return True

    def stop_bgm(self, fade_sec=0.45):
        self.play_bgm(None, fade_sec=fade_sec)

    def _start_bgm_now(self, track_name):
        mixer = self._get_mixer()
        self.current_bgm = track_name
        self._pending_bgm = None
        if mixer is None:
            return

        if track_name is None:
            try:
                mixer.music.stop()
            except Exception:
                pass
            self._bgm_fade_state = "IDLE"
            self._bgm_fade_level = 0.0
            return

        path = self.resolve_bgm_path(track_name)
        if not path:
            self.current_bgm = None
            return

        try:
            mixer.music.load(path)
            self._bgm_fade_level = 0.0
            self._apply_bgm_volume()
            mixer.music.play(-1)
            self._bgm_fade_state = "FADING_IN"
        except Exception:
            self.current_bgm = None
            self._bgm_fade_state = "IDLE"

    def update(self, dt):
        """Advance BGM fade & ducking smoothly every frame."""
        if not self.enabled:
            return

        changed = False
        if abs(self._bgm_duck - self._bgm_target_duck) > 0.002:
            step = min(1.0, dt * 4.5)
            self._bgm_duck += (self._bgm_target_duck - self._bgm_duck) * step
            changed = True

        if self._bgm_fade_state == "FADING_OUT":
            self._bgm_fade_level = max(0.0, self._bgm_fade_level - dt * self._bgm_fade_speed)
            changed = True
            if self._bgm_fade_level <= 0.001:
                self._start_bgm_now(self._pending_bgm)

        elif self._bgm_fade_state == "FADING_IN":
            self._bgm_fade_level = min(1.0, self._bgm_fade_level + dt * self._bgm_fade_speed)
            changed = True
            if self._bgm_fade_level >= 0.999:
                self._bgm_fade_level = 1.0
                self._bgm_fade_state = "IDLE"

        if changed:
            self._apply_bgm_volume()

    # ------------------------------------------------------------------
    # Sound Effects Playback
    # ------------------------------------------------------------------

    def play(self, name, volume_scale=1.0, cooldown_override=None):
        """Play a registered SFX with anti-repetition variant cycling & cooldown."""
        if not self.enabled or self.muted:
            return False

        spec = SFX_REGISTRY.get(name)
        if spec is None:
            return False

        sounds = self._sounds.get(name)
        if not sounds:
            return False

        _, base_vol, min_cd = spec
        cd = min_cd if cooldown_override is None else cooldown_override
        now = self._clock_fn()
        last_t = self._last_played.get(name, -999.0)
        if now - last_t < cd:
            return False
        self._last_played[name] = now

        if len(sounds) == 1:
            idx = 0
        else:
            prev = self._last_variant.get(name, -1)
            choices = [i for i in range(len(sounds)) if i != prev]
            idx = random.choice(choices)
            self._last_variant[name] = idx

        vol = self.effective_sfx_volume(base_vol, volume_scale)
        if vol <= 0.001:
            return False

        snd = sounds[idx]
        try:
            snd.set_volume(vol)
            snd.play()
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Semantic Convenience Helpers (Readable Call Sites Across the Game)
    # ------------------------------------------------------------------

    def play_hover(self):
        return self.play("ui_hover")

    def play_click(self):
        return self.play("ui_click")

    def play_confirm(self):
        return self.play("ui_confirm")

    def play_back(self):
        return self.play("ui_back")

    def play_deny(self):
        return self.play("ui_deny")

    def play_start_game(self):
        return self.play("start_game")

    def play_countdown(self, step_idx):
        if step_idx >= 3:
            return self.play("countdown_go")
        return self.play(f"countdown_{max(0, min(2, int(step_idx)))}")

    def play_punch_whiff(self, is_rapid=False):
        return self.play(
            "punch_whiff",
            volume_scale=0.65 if is_rapid else 1.0,
            cooldown_override=0.065 if is_rapid else 0.035,
        )

    def play_punch_hit(self, is_crit=False, is_rapid=False, has_splash=False):
        scale = 0.78 if is_rapid else 1.0
        played = self.play("punch_crit" if is_crit else "punch_hit", volume_scale=scale)
        if has_splash:
            self.play("punch_splash", volume_scale=0.85 if is_rapid else 1.0)
        return played

    def play_slime_kill(self, combo=1):
        played = self.play("slime_kill")
        if combo >= 2:
            tier = min(7, int(combo) - 2)
            self.play(f"combo_{tier}")
        return played

    def play_shiny_spawn(self):
        return self.play("coin_gold", volume_scale=0.58, cooldown_override=0.18)

    def play_shiny_hit(self):
        return self.play("coin_bounce", volume_scale=1.15, cooldown_override=0.04)

    def play_shiny_kill(self, combo=1):
        played = self.play_slime_kill(combo=combo)
        self.play("coin_gold", volume_scale=0.95, cooldown_override=0.02)
        self.play("upgrade_buy", volume_scale=0.58, cooldown_override=0.08)
        return played

    def play_combo_break(self):
        return self.play("combo_break")

    def play_coin_bounce(self):
        return self.play("coin_bounce")

    def play_coin_collect(self, tier="bronze"):
        key = f"coin_{tier}" if tier in ("bronze", "silver", "gold") else "coin_bronze"
        return self.play(key)

    def play_timer_tick(self, secs_left):
        if secs_left <= 3:
            return self.play("timer_urgent")
        return self.play("timer_tick")

    def play_lady_talk(self, sad=False):
        return self.play("lady_sad" if sad else "lady_talk")

    def play_upgrade(self, is_keystone=False):
        return self.play("upgrade_keystone" if is_keystone else "upgrade_buy")

    def play_merged_emerge(self):
        return self.play("merged_emerge")

    def play_merged_grab(self):
        return self.play("merged_grab")

    def play_merged_slash(self):
        return self.play("merged_slash")

    def play_merged_block(self):
        return self.play("merged_block")

    def play_merged_defy(self):
        return self.play("merged_defy")


audio = AudioManager()
