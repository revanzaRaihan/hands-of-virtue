"""Day 3 Vessel Cutscene, The Merged Elite, and Fourth-Wall Screen-Attack combat system.

Pure logic helpers are kept separate from Pygame rendering so every trigger rule,
cutscene phase transition, light-attack right-click block, and heavy-attack spam-click
defy struggle can be deterministically unit tested headless.
"""

import json
import math
import os
import random

try:
    import pygame
except ImportError:
    pygame = None

from audio import audio
from effects import FloatingText, ImpactRing, Particle
from fonts import get_font
from settings import (
    ASSETS_DIR,
    BASE_HP,
    BASE_REWARD,
    GOLD_COLOR,
    HEIGHT,
    HP_SCALE,
    REWARD_SCALE,
    STATUE_SPEED,
    WIDTH,
)
from ui_theme import (
    UI_OUTER_INK,
    UI_TEXT_SHADOW,
    draw_ui_badge,
    draw_ui_divider,
    draw_ui_panel,
)


DAY3_TRIGGER_ROUND = 3
DAY3_TRIGGER_ELAPSED = 20.0

LIGHT_TELEGRAPH_DUR = 1.10
LIGHT_STRIKE_DUR = 0.40
LIGHT_HIT_TIME_PENALTY = 3.0

HEAVY_TELEGRAPH_DUR = 1.00
HEAVY_GRAB_MAX_DUR = 5.20
HEAVY_RELEASE_DUR = 0.45
HEAVY_CLICK_GAIN = 0.135
HEAVY_DECAY_PER_SEC = 0.11
HEAVY_FAIL_TIME_PENALTY = 5.0

STAGGER_LIGHT_BLOCK_DUR = 2.00
STAGGER_HEAVY_DEFY_DUR = 2.50
STAGGER_DAMAGE_MULT = 1.50


def should_trigger_day3_vessel(round_number, elapsed_sec, already_triggered=False):
    """Return True when Day 3 has reached 20s elapsed on the battleground and hasn't triggered yet."""
    if already_triggered:
        return False
    return int(round_number) == DAY3_TRIGGER_ROUND and float(elapsed_sec) >= DAY3_TRIGGER_ELAPSED


def compute_merged_stats(level=3):
    """Pure stat calculation for The Merged elite vessel."""
    lvl = max(1, int(level))
    slime_hp = max(1, int(round(BASE_HP * (HP_SCALE ** (lvl - 1)))))
    slime_reward = max(1, int(round(BASE_REWARD * (REWARD_SCALE ** (lvl - 1)))))
    max_hp = max(45, int(round(slime_hp * 5.8)))
    reward = max(25, int(round(slime_reward * 6.5)))
    speed = STATUE_SPEED * 0.72
    return max_hp, reward, speed


def compute_camera_crop(width, height, zoom, focus_x=None, focus_y=None):
    """Return clamped (crop_x, crop_y, crop_w, crop_h) for smooth cinematic camera pan & zoom."""
    z = max(1.0, float(zoom))
    if z <= 1.001:
        return (0, 0, int(width), int(height))
    crop_w = max(2, min(int(width), int(round(width / z))))
    crop_h = max(2, min(int(height), int(round(height / z))))
    fx = width * 0.5 if focus_x is None else float(focus_x)
    fy = height * 0.5 if focus_y is None else float(focus_y)
    crop_x = int(round(fx - crop_w * 0.5))
    crop_y = int(round(fy - crop_h * 0.5))
    crop_x = max(0, min(int(width) - crop_w, crop_x))
    crop_y = max(0, min(int(height) - crop_h, crop_y))
    return (crop_x, crop_y, crop_w, crop_h)


def _load_sheet(meta_name, sheet_name):
    if pygame is None or not pygame.display.get_init() or pygame.display.get_surface() is None:
        return None, None, None
    meta_path = os.path.join(ASSETS_DIR, meta_name)
    sheet_path = os.path.join(ASSETS_DIR, sheet_name)
    if not (os.path.exists(meta_path) and os.path.exists(sheet_path)):
        return None, None, None
    with open(meta_path, "r", encoding="utf-8") as fp:
        meta = json.load(fp)
    sheet = pygame.image.load(sheet_path).convert_alpha()
    fw, fh = meta["frame_width"], meta["frame_height"]
    anims = {}
    flipped = {}
    for name, info in meta["animations"].items():
        row = info["row"]
        frames = []
        flips = []
        for i in range(info["frames"]):
            fr = sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
            frames.append(fr)
            flips.append(pygame.transform.flip(fr, True, False))
        anims[name] = frames
        flipped[name] = flips
    return anims, flipped, meta["animations"]


class _FourthWallAssets:
    loaded = False
    arm_left = None
    arm_right = None
    light_swipe = None
    screen_crack = None
    slime_run_frames = None
    slime_run_frames_flip = None

    @classmethod
    def ensure_loaded(cls):
        if cls.loaded:
            return
        if pygame is None or not pygame.display.get_init() or pygame.display.get_surface() is None:
            return
        cls.loaded = True

        arm_path = os.path.join(ASSETS_DIR, "merged_arm_heavy.png")
        if os.path.exists(arm_path):
            cls.arm_left = pygame.image.load(arm_path).convert_alpha()
            cls.arm_right = pygame.transform.flip(cls.arm_left, True, False)

        swipe_path = os.path.join(ASSETS_DIR, "merged_swipe_light.png")
        if os.path.exists(swipe_path):
            cls.light_swipe = pygame.image.load(swipe_path).convert_alpha()

        crack_path = os.path.join(ASSETS_DIR, "screen_crack_overlay.png")
        if os.path.exists(crack_path):
            cls.screen_crack = pygame.image.load(crack_path).convert_alpha()

        sl_anims, sl_flip, _ = _load_sheet("slime_sheet.json", "slime_sheet.png")
        if sl_anims:
            key = "walk" if "walk" in sl_anims else ("sprint" if "sprint" in sl_anims else None)
            if key is not None:
                cls.slime_run_frames = sl_anims[key]
                cls.slime_run_frames_flip = sl_flip[key]


# ---------------------------------------------------------------------------
# Day 3 In-World Horror Transformation Cutscene
# ---------------------------------------------------------------------------

class Day3VesselCutscene:
    """Slow cinematic in-world sequence on the grass battleground at Day 3, 20s elapsed:
    1. STAGGER_WALK: Girl emerges from the left forest treeline, staggering slowly into the clearing while the camera tracks her.
    2. COLLAPSE:     Her legs give out in the middle of the grass; camera closes in then widens as slimes push out of the forest.
    3. STICK_LEGS:   Slimes emerge from the right/bottom-right forest trees, creeping across the grass to stick to her legs.
    4. STICK_TORSO:  Slimes emerge from the top/bottom woods, crawling onto her curled torso as camera dollies closer.
    5. STICK_HEAD:   Slimes emerge from the left woods, closing over her head in an intimate close-up as the slime pile swells.
    6. EMERGE:       Dramatic camera pull-back -> THE MERGED (melted slime monster with girl curled inside) awakens!
    """

    _anims = None
    _anim_meta = None

    STAGGER_DUR = 4.10
    COLLAPSE_DUR = 2.25
    STICK_LEGS_DUR = 2.75
    STICK_TORSO_DUR = 2.75
    STICK_HEAD_DUR = 2.85
    EMERGE_DUR = 1.85

    def __init__(self, headless=False):
        self.headless = headless
        self.active = False
        self.phase = "IDLE"  # IDLE, STAGGER_WALK, COLLAPSE, STICK_LEGS, STICK_TORSO, STICK_HEAD, EMERGE, DONE
        self.phase_timer = 0.0
        self.girl_x = 12.0
        self.girl_y = float(HEIGHT // 2 + 12)
        self.center_x = float(WIDTH // 2)
        self.center_y = float(HEIGHT // 2 + 12)
        self.anim_state = "stagger_walk"
        self.anim_timer = 0.0
        self.frame_index = 0
        self.swarm_slimes = []
        self.flash_alpha = 0.0
        self.vignette_alpha = 0.0
        self.merged_spawned = False
        self._step_sound_cd = 0.0
        self._collapse_thud_played = False
        self._girl_forest_rustled = False
        self._slime_anim_t = 0.0

        # Smooth cinematic camera state (zoom + world-space focus point)
        self.cam_zoom = 1.0
        self.cam_x = float(WIDTH // 2)
        self.cam_y = float(HEIGHT // 2)

        if not headless:
            self._load_sprites()

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return
        anims, _, meta = _load_sheet("girl_vessel_sheet.json", "girl_vessel_sheet.png")
        if anims is not None:
            cls._anims = anims
            cls._anim_meta = meta

    def get_camera_state(self):
        """Return (zoom, focus_x, focus_y) for cinematic viewport framing."""
        if not self.active:
            return (1.0, float(WIDTH // 2), float(HEIGHT // 2))
        return (self.cam_zoom, self.cam_x, self.cam_y)

    def start(self):
        self.active = True
        self.phase = "STAGGER_WALK"
        self.phase_timer = 0.0
        # Start deep inside the left forest canopy so she physically emerges out of the woods
        self.girl_x = 12.0
        self.girl_y = self.center_y
        self.anim_state = "stagger_walk"
        self.anim_timer = 0.0
        self.frame_index = 0
        self.flash_alpha = 0.0
        self.vignette_alpha = 0.0
        self.merged_spawned = False
        self._step_sound_cd = 0.35
        self._collapse_thud_played = False
        self._girl_forest_rustled = False
        self._slime_anim_t = 0.0
        self.cam_zoom = 1.0
        self.cam_x = float(WIDTH // 2)
        self.cam_y = float(HEIGHT // 2)
        self.swarm_slimes = self._build_swarm_slimes()
        audio.set_bgm_duck(0.48)

    def _build_swarm_slimes(self):
        """Build 3 waves of slimes starting strictly inside the forest perimeter (under the canopy).

        Each slime stays hidden beneath `env.draw_foreground` until its wave starts creeping out of
        the woods—so slimes visibly emerge from the forest trees rather than spawning in open grass.
        """
        specs = [
            # (wave, sx, sy, tx_off, ty_off, delay, travel_dur)
            # Wave 0 -> emerge from right & bottom-right forest trees toward her bare legs/feet
            (0, float(WIDTH - 8), self.center_y + 18.0, 26.0, 22.0, 0.00, 2.35),
            (0, float(WIDTH - 10), self.center_y - 115.0, 22.0, 16.0, 0.32, 2.50),
            (0, self.center_x + 250.0, float(HEIGHT - 8), 18.0, 28.0, 0.58, 2.20),
            # Wave 1 -> emerge from top, bottom, and lower-right forest trees toward her curled torso
            (1, self.center_x + 36.0, 8.0, 4.0, 14.0, 0.00, 2.35),
            (1, self.center_x - 32.0, float(HEIGHT - 8), 0.0, 22.0, 0.35, 2.30),
            (1, float(WIDTH - 10), self.center_y + 150.0, 10.0, 16.0, 0.65, 2.65),
            # Wave 2 -> emerge from left forest trees toward her bowed head
            (2, 8.0, self.center_y - 96.0, -20.0, 12.0, 0.05, 2.65),
            (2, 8.0, self.center_y + 92.0, -18.0, 18.0, 0.45, 2.70),
        ]
        slimes = []
        for wave, sx, sy, ox, oy, delay, travel_dur in specs:
            tx = self.center_x + ox
            ty = self.center_y + oy
            slimes.append({
                "wave": wave,
                "sx": sx,
                "sy": sy,
                "x": sx,
                "y": sy,
                "tx": tx,
                "ty": ty,
                "delay": delay,
                "travel_dur": travel_dur,
                "move_timer": 0.0,
                "started": False,
                "rustled": False,
                "progress": 0.0,
                "absorbed": False,
                "facing_right": sx < tx,
                "scale": 0.92 + (wave * 0.04),
                "visible": True,
            })
        return slimes

    def _spawn_forest_rustle(self, x, y, particles=None):
        """Spawn dark-emerald forest leaf/bush rustle particles as an entity pushes out of the trees."""
        if particles is None:
            return
        for _ in range(7):
            particles.append(
                Particle(
                    x + random.uniform(-10, 10),
                    y + random.uniform(-10, 10),
                    random.choice([(24, 68, 36), (42, 96, 48), (64, 128, 58)]),
                    speed_range=(20, 74),
                    size_range=(3, 5),
                    life_range=(0.30, 0.62),
                )
            )

    def _is_inside_forest_border(self, x, y):
        return x < 84.0 or x > (WIDTH - 84.0) or y < 76.0 or y > (HEIGHT - 76.0)

    def _advance_anim(self, dt):
        fps_map = {
            "stagger_walk": 6.0,
            "collapse": 5.0,
            "curled_legs": 5.0,
            "curled_torso": 5.0,
            "curled_head": 4.0,
        }
        count_map = {
            "stagger_walk": 8,
            "collapse": 6,
            "curled_legs": 6,
            "curled_torso": 6,
            "curled_head": 6,
        }
        loop_map = {
            "stagger_walk": True,
            "collapse": False,
            "curled_legs": True,
            "curled_torso": True,
            "curled_head": False,
        }

        if self._anim_meta and self.anim_state in self._anim_meta:
            info = self._anim_meta[self.anim_state]
            fps = float(info["fps"])
            frames = int(info["frames"])
            loop = bool(info["loop"])
        else:
            fps = fps_map.get(self.anim_state, 5.0)
            frames = count_map.get(self.anim_state, 6)
            loop = loop_map.get(self.anim_state, True)

        self.anim_timer += dt
        step = 1.0 / max(1.0, fps)
        while self.anim_timer >= step:
            self.anim_timer -= step
            if self.frame_index + 1 < frames:
                self.frame_index += 1
            elif loop:
                self.frame_index = 0

    def _set_anim(self, name):
        if self.anim_state != name:
            self.anim_state = name
            self.anim_timer = 0.0
            self.frame_index = 0

    def _launch_wave(self, wave_idx):
        for sl in self.swarm_slimes:
            if sl["wave"] == wave_idx:
                sl["started"] = True

    def _advance_started_slimes(self, dt, particles=None, shake=None):
        """Advance every launched slime smoothly from the forest perimeter toward its body target."""
        stuck_by_wave = {0: False, 1: False, 2: False}
        for sl in self.swarm_slimes:
            if sl["absorbed"]:
                stuck_by_wave[sl["wave"]] = True
                continue
            if not sl["started"]:
                continue
            sl["move_timer"] += dt
            local_t = sl["move_timer"] - sl["delay"]
            if local_t <= 0.0:
                continue
            u = min(1.0, local_t / max(0.1, sl["travel_dur"]))
            # Smooth creeping motion out of the woods across the grass
            eased = u * u * (3.0 - 2.0 * u)
            sl["progress"] = eased
            sl["x"] = sl["sx"] + (sl["tx"] - sl["sx"]) * eased
            sl["y"] = sl["sy"] + (sl["ty"] - sl["sy"]) * eased

            # Trigger leaf-rustle VFX the instant the slime breaks through the forest treeline
            if not sl["rustled"] and not self._is_inside_forest_border(sl["x"], sl["y"]):
                sl["rustled"] = True
                self._spawn_forest_rustle(sl["x"], sl["y"], particles=particles)

            # Softly flatten & cling as the slime melts onto her body
            if u > 0.84:
                sl["scale"] = max(0.45, 0.94 - (u - 0.84) * 2.8)
            if u >= 1.0:
                sl["absorbed"] = True
                stuck_by_wave[sl["wave"]] = True
                audio.play("slime_kill", volume_scale=0.45, cooldown_override=0.14)
                if shake is not None:
                    shake.trigger(3, 0.12)
                if particles is not None:
                    for _ in range(5):
                        particles.append(
                            Particle(
                                sl["tx"],
                                sl["ty"],
                                random.choice([(68, 174, 78), (118, 218, 96), (40, 120, 62)]),
                                speed_range=(18, 65),
                                size_range=(2, 5),
                                life_range=(0.28, 0.56),
                            )
                        )
        return stuck_by_wave

    def _update_camera(self, dt):
        """Choreograph smooth cinematic pan & dolly zoom across every cutscene beat."""
        target_zoom = 1.0
        target_x = float(WIDTH // 2)
        target_y = float(HEIGHT // 2)
        rate = 2.6

        if self.phase == "STAGGER_WALK":
            p = min(1.0, self.phase_timer / self.STAGGER_DUR)
            # Frame left treeline as she emerges, then track smoothly rightward with a slow dolly-in
            target_zoom = 1.06 + 0.24 * p
            target_x = max(160.0, min(self.center_x, self.girl_x + 70.0))
            target_y = self.center_y - 4.0
            rate = 2.4

        elif self.phase == "COLLAPSE":
            p = min(1.0, self.phase_timer / self.COLLAPSE_DUR)
            if p < 0.52:
                # Hold tight & push gently in as her legs buckle and she falls to the grass
                sub_p = p / 0.52
                target_zoom = 1.30 + 0.10 * sub_p
                target_x = self.center_x
                target_y = self.center_y + 2.0
                rate = 2.8
            else:
                # Subtle horror widen & glance right to reveal slimes emerging from the forest treeline!
                sub_p = (p - 0.52) / 0.48
                target_zoom = 1.40 - 0.28 * sub_p
                target_x = self.center_x + 72.0 * sub_p
                target_y = self.center_y + 4.0
                rate = 2.2

        elif self.phase == "STICK_LEGS":
            p = min(1.0, self.phase_timer / self.STICK_LEGS_DUR)
            # Start wide enough to watch right-forest slimes crawl in, then dolly slowly onto her legs
            target_zoom = 1.12 + 0.26 * p
            target_x = self.center_x + 56.0 * (1.0 - p) + 16.0 * p
            target_y = self.center_y + 10.0
            rate = 2.1

        elif self.phase == "STICK_TORSO":
            p = min(1.0, self.phase_timer / self.STICK_TORSO_DUR)
            # Slow oppressive push-in gliding from her legs across her curled torso
            target_zoom = 1.38 + 0.14 * p
            target_x = self.center_x + 16.0 * (1.0 - p) + 2.0 * p
            target_y = self.center_y + 6.0 * (1.0 - p) + 2.0 * p
            rate = 2.0

        elif self.phase == "STICK_HEAD":
            p = min(1.0, self.phase_timer / self.STICK_HEAD_DUR)
            # Claustrophobic close-up on her bowed head & the rising green slime pile
            target_zoom = 1.52 + 0.14 * p
            target_x = self.center_x - 10.0 * p
            target_y = self.center_y - 2.0
            rate = 2.0

        elif self.phase == "EMERGE":
            p = min(1.0, self.phase_timer / self.EMERGE_DUR)
            eased = 1.0 - (1.0 - p) ** 3
            # Dramatic smooth pull-back to full battleground arena framing as The Merged awakens!
            target_zoom = 1.66 * (1.0 - eased) + 1.0 * eased
            target_x = (self.center_x - 10.0) * (1.0 - eased) + (WIDTH * 0.5) * eased
            target_y = (self.center_y - 2.0) * (1.0 - eased) + (HEIGHT * 0.5) * eased
            rate = 5.2

        lerp = 1.0 - math.exp(-max(0.0, dt) * rate)
        self.cam_zoom += (target_zoom - self.cam_zoom) * lerp
        self.cam_x += (target_x - self.cam_x) * lerp
        self.cam_y += (target_y - self.cam_y) * lerp

    def update(self, dt, shake=None, particles=None, rings=None):
        """Advance slow cinematic cutscene. Returns 'SPAWN_MERGED' on EMERGE, 'DONE' on finish, else None."""
        if not self.active:
            return None

        self.phase_timer += dt
        self._slime_anim_t += dt
        self._advance_anim(dt)

        if self.flash_alpha > 0.0:
            self.flash_alpha = max(0.0, self.flash_alpha - dt * 190.0)

        stuck_by_wave = self._advance_started_slimes(dt, particles=particles, shake=shake)

        if self.phase == "STAGGER_WALK":
            p = min(1.0, self.phase_timer / self.STAGGER_DUR)
            # Slow heavy staggered limp from inside the left forest (x=12) to the middle of the clearing
            stagger_p = min(1.0, max(0.0, p - 0.020 * math.sin(p * math.pi * 7.0)))
            self.girl_x = 12.0 + (self.center_x - 12.0) * stagger_p
            self.girl_y = self.center_y + abs(math.sin(p * math.pi * 7.0)) * 2.4
            self.vignette_alpha = min(115.0, p * 115.0)
            if not self._girl_forest_rustled and self.girl_x >= 84.0:
                self._girl_forest_rustled = True
                self._spawn_forest_rustle(self.girl_x - 12.0, self.girl_y, particles=particles)
            self._step_sound_cd -= dt
            if self._step_sound_cd <= 0.0:
                self._step_sound_cd = 0.58
                audio.play("footstep", volume_scale=0.50)
                if particles is not None and self.girl_x >= 72.0:
                    particles.append(
                        Particle(
                            self.girl_x - 8,
                            self.girl_y + 34,
                            (112, 134, 88),
                            speed_range=(10, 34),
                            size_range=(2, 4),
                            life_range=(0.24, 0.44),
                        )
                    )
            if self.phase_timer >= self.STAGGER_DUR:
                self.phase = "COLLAPSE"
                self.phase_timer = 0.0
                self.girl_x = self.center_x
                self.girl_y = self.center_y
                self._set_anim("collapse")

        elif self.phase == "COLLAPSE":
            p = min(1.0, self.phase_timer / self.COLLAPSE_DUR)
            self.vignette_alpha = 115.0 + p * 25.0
            if not self._collapse_thud_played and p >= 0.46:
                self._collapse_thud_played = True
                audio.play("footstep", volume_scale=0.72)
                if shake is not None:
                    shake.trigger(3, 0.14)
                if particles is not None:
                    for _ in range(6):
                        particles.append(
                            Particle(
                                self.center_x + random.uniform(-16, 16),
                                self.center_y + 32,
                                (104, 128, 82),
                                speed_range=(16, 48),
                                size_range=(2, 4),
                                life_range=(0.26, 0.50),
                            )
                        )
            # Launch Wave 0 right after she falls so they physically emerge from the right forest canopy!
            if p >= 0.48:
                self._launch_wave(0)
            if self.phase_timer >= self.COLLAPSE_DUR:
                self.phase = "STICK_LEGS"
                self.phase_timer = 0.0

        elif self.phase == "STICK_LEGS":
            p = min(1.0, self.phase_timer / self.STICK_LEGS_DUR)
            self.vignette_alpha = 140.0 + p * 20.0
            self._launch_wave(0)
            # Launch Wave 1 midway so top/bottom forest slimes start crawling out of the woods seamlessly
            if p >= 0.45:
                self._launch_wave(1)
            if stuck_by_wave[0] or p >= 0.52:
                self._set_anim("curled_legs")
            if self.phase_timer >= self.STICK_LEGS_DUR:
                for sl in self.swarm_slimes:
                    if sl["wave"] == 0:
                        sl["absorbed"] = True
                self.phase = "STICK_TORSO"
                self.phase_timer = 0.0

        elif self.phase == "STICK_TORSO":
            p = min(1.0, self.phase_timer / self.STICK_TORSO_DUR)
            self.vignette_alpha = 160.0 + p * 20.0
            self._launch_wave(1)
            # Launch Wave 2 midway so left-forest slimes start creeping out of the western woods
            if p >= 0.42:
                self._launch_wave(2)
            if stuck_by_wave[1] or p >= 0.48:
                self._set_anim("curled_torso")
            if self.phase_timer >= self.STICK_TORSO_DUR:
                for sl in self.swarm_slimes:
                    if sl["wave"] == 1:
                        sl["absorbed"] = True
                self.phase = "STICK_HEAD"
                self.phase_timer = 0.0

        elif self.phase == "STICK_HEAD":
            p = min(1.0, self.phase_timer / self.STICK_HEAD_DUR)
            self.vignette_alpha = 180.0 + p * 25.0
            self._launch_wave(2)
            if stuck_by_wave[2] or p >= 0.42:
                self._set_anim("curled_head")
            if self.phase_timer >= self.STICK_HEAD_DUR:
                for sl in self.swarm_slimes:
                    sl["absorbed"] = True
                self.phase = "EMERGE"
                self.phase_timer = 0.0
                self.flash_alpha = 195.0
                self.merged_spawned = True
                audio.play_merged_emerge()
                if shake is not None:
                    shake.trigger(12, 0.42)
                if rings is not None:
                    rings.append(
                        ImpactRing(
                            self.center_x,
                            self.center_y + 8,
                            max_radius=122,
                            color=(110, 214, 96),
                            duration=0.46,
                            width=4,
                        )
                    )
                    rings.append(
                        ImpactRing(
                            self.center_x,
                            self.center_y + 8,
                            max_radius=86,
                            color=(168, 52, 56),
                            duration=0.38,
                            width=3,
                        )
                    )
                if particles is not None:
                    for _ in range(20):
                        particles.append(
                            Particle(
                                self.center_x,
                                self.center_y + 6,
                                random.choice([(68, 174, 78), (118, 218, 96), (176, 56, 56)]),
                                speed_range=(55, 195),
                                size_range=(3, 6),
                                life_range=(0.35, 0.72),
                            )
                        )
                self._update_camera(dt)
                return "SPAWN_MERGED"

        elif self.phase == "EMERGE":
            p = min(1.0, self.phase_timer / self.EMERGE_DUR)
            self.vignette_alpha = max(0.0, 205.0 * (1.0 - p))
            if self.phase_timer >= self.EMERGE_DUR:
                self.phase = "DONE"
                self.active = False
                self.cam_zoom = 1.0
                self.cam_x = float(WIDTH // 2)
                self.cam_y = float(HEIGHT // 2)
                audio.set_bgm_duck(1.0)
                return "DONE"

        self._update_camera(dt)
        return None

    def draw_world(self, surface, offset=(0, 0)):
        if not self.active or pygame is None:
            return
        self._load_sprites()
        _FourthWallAssets.ensure_loaded()

        # Draw girl sprite throughout STAGGER_WALK -> COLLAPSE -> STICK_LEGS -> STICK_TORSO -> STICK_HEAD
        if self.phase in ("STAGGER_WALK", "COLLAPSE", "STICK_LEGS", "STICK_TORSO", "STICK_HEAD") and self._anims:
            frames = self._anims.get(self.anim_state, [])
            if frames:
                fr = frames[min(self.frame_index, len(frames) - 1)]
                jx = 0
                if self.phase in ("STICK_LEGS", "STICK_TORSO"):
                    jx = int(math.sin(self.phase_timer * 24.0) * 1.6)
                elif self.phase == "STICK_HEAD":
                    jx = int(math.sin(self.phase_timer * 32.0) * 1.2)
                cx = int(self.girl_x + jx + offset[0])
                cy = int(self.girl_y - 22 + offset[1])
                rect = fr.get_rect(center=(cx, cy))
                surface.blit(fr, rect)

        # Draw slimes emerging physically from beneath the forest canopy and creeping onto her body
        if self.phase in ("COLLAPSE", "STICK_LEGS", "STICK_TORSO", "STICK_HEAD") and _FourthWallAssets.slime_run_frames:
            frames_r = _FourthWallAssets.slime_run_frames
            frames_l = _FourthWallAssets.slime_run_frames_flip
            f_idx = int(self._slime_anim_t * 6.5) % len(frames_r)
            for sl in sorted(self.swarm_slimes, key=lambda item: item["y"]):
                if not sl["started"] or sl["absorbed"]:
                    continue
                spr = (frames_r if sl["facing_right"] else frames_l)[f_idx]
                sc = sl["scale"]
                if abs(sc - 1.0) > 0.04:
                    spr = pygame.transform.scale(
                        spr,
                        (max(8, int(spr.get_width() * sc)), max(8, int(spr.get_height() * sc))),
                    )
                rect = spr.get_rect(center=(int(sl["x"] + offset[0]), int(sl["y"] - 8 + offset[1])))
                surface.blit(spr, rect)

    def draw_screen_fx(self, screen):
        if not self.active or pygame is None:
            return
        # Atmospheric dark emerald-obsidian dread vignette
        if self.vignette_alpha > 4.0:
            a = int(min(180, self.vignette_alpha))
            vig = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            for i, thickness in enumerate((96, 56, 26)):
                step_a = int(a * (0.28 + i * 0.24))
                pygame.draw.rect(vig, (10, 14, 12, step_a), (0, 0, WIDTH, thickness))
                pygame.draw.rect(vig, (10, 14, 12, step_a), (0, HEIGHT - thickness, WIDTH, thickness))
                pygame.draw.rect(vig, (10, 14, 12, step_a), (0, thickness, thickness, HEIGHT - thickness * 2))
                pygame.draw.rect(vig, (10, 14, 12, step_a), (WIDTH - thickness, thickness, thickness, HEIGHT - thickness * 2))
            screen.blit(vig, (0, 0))

        # Slow cinematic captions matching each stage of the sequence
        captions = {
            "STAGGER_WALK": "A lone girl staggers slowly out of the woods...",
            "COLLAPSE": "Her strength gives out in the middle of the field...",
            "STICK_LEGS": "Slimes emerge from the forest... clinging to her legs...",
            "STICK_TORSO": "Thick green ooze crawls slowly across her torso...",
            "STICK_HEAD": "It closes over her head... swallowing her whole...",
        }
        msg = captions.get(self.phase)
        if msg:
            fnt = get_font(16, bold=True)
            tw = fnt.size(msg)[0] + 44
            bar = pygame.Rect(WIDTH // 2 - tw // 2, HEIGHT - 76, tw, 38)
            rim_col = (118, 178, 108) if self.phase.startswith("STICK") else (176, 134, 104)
            draw_ui_badge(screen, bar, label=msg, font=fnt, rim=rim_col, text_col=(244, 232, 214), align="center")

        # Soft emerald pulse on vessel emergence
        if self.flash_alpha > 2.0:
            fl = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fl.fill((82, 164, 92, int(min(200, self.flash_alpha))))
            screen.blit(fl, (0, 0))


# ---------------------------------------------------------------------------
# THE MERGED — Elite Vessel Enemy with Fourth-Wall Screen Attacks
# ---------------------------------------------------------------------------

class MergedElite:
    """Elite enemy introduced on Day 3.
    Compatible with the Statue mob interface, plus fourth-wall screen-attack state machine:
      - Light Attack: telegraphed green-red claw slash into the screen -> Right Click to Block & Stagger!
      - Heavy Attack: throws elongated green-reddish arms gripping the viewport glass -> Spam Left Click to Defy & Break Free!
    """

    _anims = None
    _anims_flipped = None
    _anim_meta = None

    def __init__(self, level=3, x=None, y=None, headless=False):
        self.headless = headless
        self.level = max(1, int(level))
        self.is_elite = True
        self.is_shiny = False
        self.radius = 52
        self.spawn_delay = 0.0
        self.entering = False
        self.facing_right = True
        self.x = float(WIDTH // 2 if x is None else x)
        self.y = float(HEIGHT // 2 + 12 if y is None else y)

        self.max_hp, self.reward, self.move_speed = compute_merged_stats(self.level)
        self.hp = self.max_hp

        ang = random.uniform(0, math.tau)
        self.vx = math.cos(ang) * self.move_speed
        self.vy = math.sin(ang) * self.move_speed

        self.state = "idle"
        self.frame_index = 0
        self.anim_timer = 0.0
        self.hit_flash_timer = 0.0

        # Fourth-Wall Attack State Machine
        # Phases: "PROWL", "LIGHT_TELEGRAPH", "LIGHT_STRIKE",
        #         "HEAVY_TELEGRAPH", "HEAVY_GRAB", "HEAVY_RELEASE", "STAGGER"
        self.attack_phase = "PROWL"
        self.attack_timer = 0.0
        self.attack_cooldown = 2.35
        self._next_is_heavy = False  # First attack is Light (teaches RMB block), second is Heavy (teaches LMB defy)

        # Light strike visual tracking
        self.light_resolved = False
        self.light_slash_timer = 0.0

        # Heavy fourth-wall grab state
        self.defy_progress = 0.0
        self.defy_clicks = 0
        self.arm_recoil = 0.0
        self.grab_intensity = 0.0
        self.grab_outcome = None  # "DEFIED" or "CRUSHED"
        self.release_timer = 0.0

        self.stagger_timer = 0.0
        self.dead_finished = False

        if not headless:
            self._load_sprites()

    @classmethod
    def _load_sprites(cls):
        if cls._anims is not None:
            return
        anims, flips, meta = _load_sheet("merged_elite_sheet.json", "merged_elite_sheet.png")
        if anims is not None:
            cls._anims = anims
            cls._anims_flipped = flips
            cls._anim_meta = meta

    def _set_state(self, state):
        if self.state != state:
            self.state = state
            self.frame_index = 0
            self.anim_timer = 0.0

    def is_alive(self):
        return self.state != "death" and not self.dead_finished

    def is_staggered(self):
        return self.attack_phase == "STAGGER" and self.stagger_timer > 0.0

    def is_grabbing_screen(self):
        return self.is_alive() and self.attack_phase == "HEAVY_GRAB"

    def is_clicked(self, mouse_pos, bonus_radius=0):
        if not self.is_alive():
            return False
        dx = mouse_pos[0] - self.x
        dy = mouse_pos[1] - (self.y - 10)
        return math.hypot(dx, dy) <= self.radius + bonus_radius

    def take_damage(self, amount):
        if not self.is_alive():
            return 0
        mult = STAGGER_DAMAGE_MULT if self.is_staggered() else 1.0
        dmg = max(1, int(round(amount * mult)))
        self.hp -= dmg
        self.hit_flash_timer = 0.14
        if self.hp <= 0:
            self.hp = 0
            self._set_state("death")
            self.attack_phase = "PROWL"
            self.defy_progress = 0.0
            self.grab_intensity = 0.0
            return self.reward

        # Only interrupt visual anim with hit if not mid-telegraph/stagger
        if self.attack_phase == "PROWL":
            self._set_state("hit")
        return 0

    def start_light_attack(self):
        self.attack_phase = "LIGHT_TELEGRAPH"
        self.attack_timer = 0.0
        self.light_resolved = False
        self._set_state("telegraph_light")
        audio.play("ui_deny", volume_scale=0.85)

    def start_heavy_attack(self):
        self.attack_phase = "HEAVY_TELEGRAPH"
        self.attack_timer = 0.0
        self.defy_progress = 0.0
        self.defy_clicks = 0
        self.arm_recoil = 0.0
        self.grab_outcome = None
        self._set_state("telegraph_heavy")
        audio.play_merged_emerge()

    def register_defy_click(self):
        """Register one left-click during HEAVY_GRAB. Returns 'DEFIED' when breaking free, 'CLICK' otherwise, or None."""
        if not self.is_grabbing_screen():
            return None
        self.defy_clicks += 1
        self.defy_progress = min(1.0, self.defy_progress + HEAVY_CLICK_GAIN)
        self.arm_recoil = 1.0
        audio.play_punch_hit(is_crit=(self.defy_progress >= 0.8), is_rapid=False, has_splash=False)
        if self.defy_progress >= 1.0:
            self.grab_outcome = "DEFIED"
            self.attack_phase = "HEAVY_RELEASE"
            self.release_timer = 0.0
            self.stagger_timer = STAGGER_HEAVY_DEFY_DUR
            self._set_state("stagger")
            audio.play_merged_defy()
            return "DEFIED"
        return "CLICK"

    def _enter_stagger(self, duration):
        self.attack_phase = "STAGGER"
        self.stagger_timer = float(duration)
        self.attack_timer = 0.0
        self._set_state("stagger")

    def _advance_sprite_anim(self, dt):
        defaults = {
            "idle": (6, 8.0, True),
            "stalk": (6, 10.0, True),
            "telegraph_light": (6, 12.0, False),
            "telegraph_heavy": (6, 12.0, False),
            "hit": (4, 20.0, False),
            "stagger": (6, 8.0, True),
            "death": (8, 12.0, False),
        }
        if self._anim_meta and self.state in self._anim_meta:
            info = self._anim_meta[self.state]
            frames, fps, loop = int(info["frames"]), float(info["fps"]), bool(info["loop"])
        else:
            frames, fps, loop = defaults.get(self.state, (6, 8.0, True))

        self.anim_timer += dt
        step = 1.0 / max(1.0, fps)
        while self.anim_timer >= step:
            self.anim_timer -= step
            self.frame_index += 1
            if self.frame_index >= frames:
                if loop:
                    self.frame_index = 0
                else:
                    if self.state == "hit":
                        self._set_state("stalk")
                    elif self.state == "death":
                        self.frame_index = frames - 1
                        self.dead_finished = True
                        return
                    else:
                        self.frame_index = frames - 1
                    break

    def update(self, dt, is_blocking=False):
        """Advance AI, animation, and fourth-wall attack state machine.

        Returns an event string when a major fourth-wall moment happens:
          - 'LIGHT_BLOCKED'
          - 'LIGHT_HIT'
          - 'HEAVY_GRAB_START'
          - 'HEAVY_CRUSHED'
          - None
        """
        if self.hit_flash_timer > 0.0:
            self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)
        if self.light_slash_timer > 0.0:
            self.light_slash_timer = max(0.0, self.light_slash_timer - dt)
        if self.arm_recoil > 0.0:
            self.arm_recoil = max(0.0, self.arm_recoil - dt * 5.8)

        self._advance_sprite_anim(dt)
        if not self.is_alive():
            return None

        event_out = None

        if self.attack_phase == "PROWL":
            if self.state not in ("stalk", "hit"):
                self._set_state("stalk")
            if self.state == "stalk":
                self.x += self.vx
                self.y += self.vy
                margin_x, margin_y = 140.0, 120.0
                if self.x <= margin_x:
                    self.x = margin_x
                    self.vx = abs(self.vx)
                elif self.x >= WIDTH - margin_x:
                    self.x = WIDTH - margin_x
                    self.vx = -abs(self.vx)
                if self.y <= margin_y:
                    self.y = margin_y
                    self.vy = abs(self.vy)
                elif self.y >= HEIGHT - margin_y:
                    self.y = HEIGHT - margin_y
                    self.vy = -abs(self.vy)
                if abs(self.vx) > 0.01:
                    self.facing_right = self.vx >= 0

            self.attack_cooldown -= dt
            if self.attack_cooldown <= 0.0:
                if self._next_is_heavy:
                    self.start_heavy_attack()
                else:
                    self.start_light_attack()
                self._next_is_heavy = not self._next_is_heavy

        elif self.attack_phase == "LIGHT_TELEGRAPH":
            self.attack_timer += dt
            if self.attack_timer >= LIGHT_TELEGRAPH_DUR:
                self.attack_phase = "LIGHT_STRIKE"
                self.attack_timer = 0.0
                self.light_resolved = False

        elif self.attack_phase == "LIGHT_STRIKE":
            self.attack_timer += dt
            if not self.light_resolved:
                if is_blocking:
                    self.light_resolved = True
                    audio.play_merged_block()
                    self._enter_stagger(STAGGER_LIGHT_BLOCK_DUR)
                    self.attack_cooldown = 3.6
                    return "LIGHT_BLOCKED"
                elif self.attack_timer >= 0.14:
                    # Strike lands on the fourth-wall glass!
                    self.light_resolved = True
                    self.light_slash_timer = 0.42
                    audio.play_merged_slash()
                    event_out = "LIGHT_HIT"
            if self.attack_timer >= LIGHT_STRIKE_DUR:
                self.attack_phase = "PROWL"
                self.attack_timer = 0.0
                self.attack_cooldown = 3.8
                self._set_state("stalk")

        elif self.attack_phase == "HEAVY_TELEGRAPH":
            self.attack_timer += dt
            if self.attack_timer >= HEAVY_TELEGRAPH_DUR:
                self.attack_phase = "HEAVY_GRAB"
                self.attack_timer = 0.0
                self.grab_intensity = 1.0
                self.defy_progress = 0.0
                audio.play_merged_grab()
                return "HEAVY_GRAB_START"

        elif self.attack_phase == "HEAVY_GRAB":
            self.attack_timer += dt
            self.grab_intensity = min(1.0, self.grab_intensity + dt * 4.5)
            # Constant muscular resistance trying to crush the screen back
            self.defy_progress = max(0.0, self.defy_progress - HEAVY_DECAY_PER_SEC * dt)
            if self.attack_timer >= HEAVY_GRAB_MAX_DUR:
                self.grab_outcome = "CRUSHED"
                self.attack_phase = "HEAVY_RELEASE"
                self.release_timer = 0.0
                self.attack_cooldown = 4.2
                audio.play_merged_grab()
                return "HEAVY_CRUSHED"

        elif self.attack_phase == "HEAVY_RELEASE":
            self.release_timer += dt
            self.grab_intensity = max(0.0, 1.0 - (self.release_timer / HEAVY_RELEASE_DUR))
            if self.release_timer >= HEAVY_RELEASE_DUR:
                self.grab_intensity = 0.0
                if self.grab_outcome == "DEFIED":
                    self._enter_stagger(STAGGER_HEAVY_DEFY_DUR)
                    self.attack_cooldown = 4.2
                else:
                    self.attack_phase = "PROWL"
                    self.attack_timer = 0.0
                    self.attack_cooldown = 4.2
                    self._set_state("stalk")

        elif self.attack_phase == "STAGGER":
            self.stagger_timer -= dt
            if self.stagger_timer <= 0.0:
                self.stagger_timer = 0.0
                self.attack_phase = "PROWL"
                self.attack_timer = 0.0
                self._set_state("stalk")

        return event_out

    def draw(self, screen, offset=(0, 0)):
        if self.dead_finished or pygame is None:
            return
        self._load_sprites()
        if not self._anims:
            return

        anim_set = self._anims if self.facing_right else self._anims_flipped
        frames = anim_set.get(self.state, anim_set["idle"])
        sprite = frames[min(self.frame_index, len(frames) - 1)]

        jx = 0
        if self.attack_phase in ("HEAVY_TELEGRAPH", "HEAVY_GRAB"):
            jx = int(math.sin(pygame.time.get_ticks() * 0.05) * 3.0)
        elif self.hit_flash_timer > 0.0:
            jx = int(math.sin(self.hit_flash_timer * 90.0) * 4.0)

        cx = int(self.x + jx + offset[0])
        cy = int(self.y - 22 + offset[1])

        # Pulsing crimson-emerald telegraph aura directly behind The Merged
        if self.attack_phase in ("LIGHT_TELEGRAPH", "HEAVY_TELEGRAPH"):
            prog = min(
                1.0,
                self.attack_timer
                / (LIGHT_TELEGRAPH_DUR if self.attack_phase == "LIGHT_TELEGRAPH" else HEAVY_TELEGRAPH_DUR),
            )
            ring_r = int(86 - prog * 34)
            col = (232, 74, 70) if self.attack_phase == "LIGHT_TELEGRAPH" else (112, 224, 92)
            aura = pygame.Surface((ring_r * 2 + 12, ring_r * 2 + 12), pygame.SRCALPHA)
            ac = ring_r + 6
            pygame.draw.circle(aura, (*col, int(55 + prog * 125)), (ac, ac), ring_r, 3)
            screen.blit(aura, (cx - ac, cy - ac + 8))

        rect = sprite.get_rect(center=(cx, cy))
        screen.blit(sprite, rect)

        # Unified dark-fantasy elite HP bar beneath The Merged
        if self.is_alive():
            bar_w = 112
            bar_h = 10
            bx = cx - bar_w // 2
            by = cy + 64
            pygame.draw.rect(screen, UI_OUTER_INK, (bx - 3, by - 3, bar_w + 6, bar_h + 6))
            pygame.draw.rect(screen, (24, 16, 19), (bx, by, bar_w, bar_h))
            ratio = max(0.0, min(1.0, self.hp / float(max(1, self.max_hp))))
            fill_w = int(bar_w * ratio)
            if fill_w > 0:
                fill_col = (234, 196, 92) if self.is_staggered() else (186, 52, 56)
                hi_col = (252, 232, 162) if self.is_staggered() else (112, 212, 92)
                pygame.draw.rect(screen, fill_col, (bx, by, fill_w, bar_h))
                pygame.draw.rect(screen, hi_col, (bx, by, fill_w, 3))
            pygame.draw.rect(screen, (176, 154, 122), (bx - 1, by - 1, bar_w + 2, bar_h + 2), 1)

            tag_font = get_font(11, bold=True)
            tag_txt = "STAGGERED! 1.5x" if self.is_staggered() else "THE MERGED"
            tag_col = GOLD_COLOR if self.is_staggered() else (238, 214, 192)
            t_sh = tag_font.render(tag_txt, True, UI_TEXT_SHADOW)
            t_fg = tag_font.render(tag_txt, True, tag_col)
            tx = cx - t_fg.get_width() // 2
            ty = by + bar_h + 4
            screen.blit(t_sh, (tx + 1, ty + 1))
            screen.blit(t_fg, (tx, ty))


# ---------------------------------------------------------------------------
# Encounter Coordinator (plugs cleanly into main.py)
# ---------------------------------------------------------------------------

class Day3EncounterController:
    """Coordinates Day 3's 20-second vessel cutscene, The Merged elite, and fourth-wall glass overlays."""

    def __init__(self, headless=False):
        self.headless = headless
        self.triggered_this_day = False
        self.cutscene = Day3VesselCutscene(headless=headless)
        self.merged = None
        self.crack_alpha = 0.0
        self.crimson_flash = 0.0
        self.intro_banner_timer = 0.0
        self.block_buffer_timer = 0.0
        self._right_held = False

    def reset_for_day(self, round_number=1):
        self.triggered_this_day = False
        self.cutscene = Day3VesselCutscene(headless=self.headless)
        self.merged = None
        self.crack_alpha = 0.0
        self.crimson_flash = 0.0
        self.intro_banner_timer = 0.0
        self.block_buffer_timer = 0.0
        self._right_held = False

    def is_cutscene_active(self):
        return self.cutscene.active

    def get_camera_state(self):
        """Return (zoom, focus_x, focus_y) driven by the Day 3 cinematic cutscene when active."""
        return self.cutscene.get_camera_state()

    def is_grabbing_screen(self):
        return self.merged is not None and self.merged.is_grabbing_screen()

    def is_blocking_active(self, right_mouse_held=False):
        return bool(right_mouse_held) or self.block_buffer_timer > 0.0

    def trigger_right_click_block(self):
        """Called on RMB down to grant a generous parry buffer window."""
        self.block_buffer_timer = 0.42
        audio.play("ui_hover", volume_scale=0.65)

    def handle_left_click(self, pos, shake=None, effects=None, rings=None, particles=None):
        """Consume left clicks while The Merged's fourth-wall arms grip the screen.
        Returns True if the click was consumed by the Defy struggle.
        """
        if not self.is_grabbing_screen():
            return False

        res = self.merged.register_defy_click()
        if shake is not None:
            shake.trigger(9 if res == "DEFIED" else 5, 0.22 if res == "DEFIED" else 0.09)
        if particles is not None:
            for _ in range(14 if res == "DEFIED" else 6):
                px = random.choice([random.randint(180, 440), random.randint(WIDTH - 440, WIDTH - 180)])
                py = random.randint(HEIGHT // 2 - 90, HEIGHT // 2 + 90)
                particles.append(
                    Particle(
                        px,
                        py,
                        random.choice([(104, 214, 88), (192, 58, 56), GOLD_COLOR]),
                        speed_range=(90, 290),
                        size_range=(3, 7),
                        life_range=(0.20, 0.48),
                    )
                )
        if rings is not None:
            rings.append(
                ImpactRing(
                    pos[0],
                    pos[1],
                    max_radius=88 if res == "DEFIED" else 42,
                    color=GOLD_COLOR if res == "DEFIED" else (146, 224, 108),
                    duration=0.28 if res == "DEFIED" else 0.16,
                    width=4 if res == "DEFIED" else 2,
                )
            )
        if res == "DEFIED":
            # Deal recoil break-free damage to The Merged
            recoil_dmg = max(5, self.merged.max_hp // 10)
            self.merged.hp = max(1, self.merged.hp - recoil_dmg)
            self.crack_alpha = max(0.0, self.crack_alpha - 110.0)
            if effects is not None:
                effects.append(FloatingText("DEFIED! BREAK FREE!", WIDTH // 2, HEIGHT // 2 - 70, GOLD_COLOR))
                effects.append(FloatingText(f"-{recoil_dmg}", self.merged.x, self.merged.y - 42, GOLD_COLOR))
        return True

    def update(
        self,
        dt,
        round_mgr,
        mobs,
        right_mouse_held=False,
        hand=None,
        shake=None,
        effects=None,
        rings=None,
        particles=None,
    ):
        """Update trigger check, cutscene, and active Merged fourth-wall interactions."""
        self._right_held = bool(right_mouse_held)
        if self.block_buffer_timer > 0.0:
            self.block_buffer_timer = max(0.0, self.block_buffer_timer - dt)
        if self.intro_banner_timer > 0.0:
            self.intro_banner_timer = max(0.0, self.intro_banner_timer - dt)
        if self.crimson_flash > 0.0:
            self.crimson_flash = max(0.0, self.crimson_flash - dt * 360.0)
        if self.crack_alpha > 0.0 and not self.is_grabbing_screen():
            self.crack_alpha = max(0.0, self.crack_alpha - dt * 55.0)

        # 1. Trigger Day 3 vessel animation once 20 seconds of battleground have elapsed
        elapsed = max(0.0, float(round_mgr.duration) - float(round_mgr.time_left))
        if should_trigger_day3_vessel(round_mgr.round_number, elapsed, self.triggered_this_day):
            self.triggered_this_day = True
            self.cutscene.start()

        # 2. If cutscene is running, update it and spawn The Merged on EMERGE
        if self.cutscene.active:
            c_evt = self.cutscene.update(dt, shake=shake, particles=particles, rings=rings)
            if c_evt == "SPAWN_MERGED":
                self.merged = MergedElite(
                    level=round_mgr.round_number,
                    x=self.cutscene.center_x,
                    y=self.cutscene.center_y,
                    headless=self.headless,
                )
                mobs.append(self.merged)
                self.intro_banner_timer = 3.2
            return

        # 3. Clean up dead Merged elite once death anim finishes
        if self.merged is not None and self.merged.dead_finished:
            if self.merged in mobs:
                mobs.remove(self.merged)
            self.merged = None
            return

        # 4. Update active Merged elite fourth-wall attacks
        if self.merged is not None:
            blocking = self.is_blocking_active(right_mouse_held)
            atk_evt = self.merged.update(dt, is_blocking=blocking)

            if atk_evt == "LIGHT_BLOCKED":
                if hand is not None:
                    hand.trigger_block_parry()
                if shake is not None:
                    shake.trigger(7, 0.16)
                if effects is not None:
                    effects.append(FloatingText("BLOCKED! STAGGERED!", self.merged.x, self.merged.y - 54, GOLD_COLOR))
                if rings is not None:
                    rings.append(
                        ImpactRing(
                            WIDTH // 2,
                            HEIGHT // 2,
                            max_radius=120,
                            color=GOLD_COLOR,
                            duration=0.28,
                            width=4,
                        )
                    )
                if particles is not None:
                    for _ in range(12):
                        particles.append(
                            Particle(
                                WIDTH // 2,
                                HEIGHT // 2,
                                random.choice([GOLD_COLOR, (255, 248, 210), (224, 186, 118)]),
                                speed_range=(110, 290),
                                size_range=(3, 6),
                                life_range=(0.20, 0.44),
                            )
                        )

            elif atk_evt == "LIGHT_HIT":
                self.crack_alpha = max(self.crack_alpha, 195.0)
                self.crimson_flash = 165.0
                round_mgr.reset_combo()
                if round_mgr.time_left > 1.5:
                    round_mgr.time_left = max(1.0, round_mgr.time_left - LIGHT_HIT_TIME_PENALTY)
                if hand is not None:
                    hand.trigger_stun(0.60)
                if shake is not None:
                    shake.trigger(15, 0.30)
                if effects is not None:
                    effects.append(
                        FloatingText(f"STRUCK! -{int(LIGHT_HIT_TIME_PENALTY)}s", WIDTH // 2, HEIGHT // 2 - 48, (242, 86, 82))
                    )

            elif atk_evt == "HEAVY_GRAB_START":
                self.crack_alpha = 235.0
                self.crimson_flash = 140.0
                if shake is not None:
                    shake.trigger(18, 0.36)

            elif atk_evt == "HEAVY_CRUSHED":
                self.crack_alpha = 255.0
                self.crimson_flash = 215.0
                round_mgr.reset_combo()
                if round_mgr.time_left > 1.5:
                    round_mgr.time_left = max(1.0, round_mgr.time_left - HEAVY_FAIL_TIME_PENALTY)
                if hand is not None:
                    hand.trigger_stun(0.80)
                if shake is not None:
                    shake.trigger(20, 0.42)
                if effects is not None:
                    effects.append(
                        FloatingText(f"CRUSHED! -{int(HEAVY_FAIL_TIME_PENALTY)}s", WIDTH // 2, HEIGHT // 2 - 54, (242, 86, 82))
                    )

    def draw_world_layer(self, surface, offset=(0, 0)):
        self.cutscene.draw_world(surface, offset=offset)

    def draw_fourth_wall_overlay(self, screen):
        """Drawn OVER both world_surf and HUD so fourth-wall arms & glass fractures break the viewport!"""
        if pygame is None:
            return
        _FourthWallAssets.ensure_loaded()

        # 1. Cutscene vignette & flash
        self.cutscene.draw_screen_fx(screen)

        # 2. Cracked fourth-wall glass overlay
        if self.crack_alpha > 4.0 and _FourthWallAssets.screen_crack is not None:
            crack = _FourthWallAssets.screen_crack.copy()
            crack.set_alpha(int(min(255, self.crack_alpha)))
            screen.blit(crack, (0, 0))

        # 3. Light attack fourth-wall claw slash across screen center
        if self.merged is not None and self.merged.light_slash_timer > 0.0 and _FourthWallAssets.light_swipe is not None:
            ratio = self.merged.light_slash_timer / 0.42
            sc = 1.0 + (1.0 - ratio) * 0.55
            sw = _FourthWallAssets.light_swipe
            scaled = pygame.transform.scale(sw, (int(sw.get_width() * sc), int(sw.get_height() * sc)))
            scaled.set_alpha(int(min(255, ratio * 280)))
            rect = scaled.get_rect(center=(WIDTH // 2, HEIGHT // 2))
            screen.blit(scaled, rect)

        # 4. Heavy fourth-wall elongated green-reddish arms gripping the viewport edges!
        if self.merged is not None and self.merged.grab_intensity > 0.02 and _FourthWallAssets.arm_left is not None:
            gi = self.merged.grab_intensity
            t_ms = pygame.time.get_ticks() / 1000.0
            # Defy progress + click recoil visibly push the massive arms back toward the screen borders!
            push_back = self.merged.defy_progress * 155.0 + self.merged.arm_recoil * 44.0
            tremble_x = math.sin(t_ms * 46.0) * (5.0 + self.merged.arm_recoil * 8.0)
            tremble_y = math.cos(t_ms * 38.0) * (4.0 + self.merged.arm_recoil * 6.0)

            # Pulsing sickly emerald-crimson vascular frame vignette
            vig = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            va = int((78 + 26 * math.sin(t_ms * 10.0)) * gi)
            pygame.draw.rect(vig, (44, 14, 18, va), (0, 0, WIDTH, 46))
            pygame.draw.rect(vig, (44, 14, 18, va), (0, HEIGHT - 46, WIDTH, 46))
            pygame.draw.rect(vig, (28, 56, 30, va), (0, 46, 56, HEIGHT - 92))
            pygame.draw.rect(vig, (28, 56, 30, va), (WIDTH - 56, 46, 56, HEIGHT - 92))
            screen.blit(vig, (0, 0))

            arm_l = _FourthWallAssets.arm_left
            arm_r = _FourthWallAssets.arm_right
            aw, ah = arm_l.get_size()

            # Left arm bursts in from x=-aw to gripping deep across the left-center glass
            lx = int(-aw + (aw * 0.96) * gi - push_back + tremble_x)
            ly = int(HEIGHT // 2 - ah // 2 - 22 + tremble_y)
            # Right arm mirrors from right edge, gripping slightly offset vertically for organic horror
            rx = int(WIDTH - (aw * 0.96) * gi + push_back - tremble_x)
            ry = int(HEIGHT // 2 - ah // 2 + 28 - tremble_y)

            screen.blit(arm_l, (lx, ly))
            screen.blit(arm_r, (rx, ry))

            # Unified dark-fantasy Defy Struggle Meter at bottom-center
            if self.merged.attack_phase == "HEAVY_GRAB":
                panel_w, panel_h = 480, 106
                panel_rect = pygame.Rect(WIDTH // 2 - panel_w // 2, HEIGHT - 134, panel_w, panel_h)
                draw_ui_panel(
                    screen,
                    panel_rect,
                    rim=(216, 114, 92) if int(t_ms * 10) % 2 == 0 else (136, 214, 102),
                    inner=(88, 44, 42),
                )
                title_f = get_font(17, bold=True)
                sub_f = get_font(12, bold=True)
                hdr = "DEFY THE GRASP!  [ SPAM LEFT CLICK ]"
                h_sh = title_f.render(hdr, True, UI_TEXT_SHADOW)
                h_fg = title_f.render(hdr, True, (252, 234, 186))
                hx = panel_rect.centerx - h_fg.get_width() // 2
                hy = panel_rect.top + 16
                screen.blit(h_sh, (hx + 1, hy + 1))
                screen.blit(h_fg, (hx, hy))

                # Tactile pixel struggle gauge
                bar_rect = pygame.Rect(panel_rect.left + 28, panel_rect.top + 48, panel_w - 56, 20)
                pygame.draw.rect(screen, UI_OUTER_INK, bar_rect.inflate(4, 4))
                pygame.draw.rect(screen, (26, 16, 20), bar_rect)
                fw = int(bar_rect.w * max(0.0, min(1.0, self.merged.defy_progress)))
                if fw > 0:
                    pygame.draw.rect(screen, (112, 206, 88), (bar_rect.x, bar_rect.y, fw, bar_rect.h))
                    pygame.draw.rect(screen, (218, 248, 156), (bar_rect.x, bar_rect.y, fw, 5))
                pygame.draw.rect(screen, (198, 172, 122), bar_rect, 2)

                time_rem = max(0.0, HEAVY_GRAB_MAX_DUR - self.merged.attack_timer)
                sub = f"BREAK FREE  {int(round(self.merged.defy_progress * 100))}%   |   {time_rem:.1f}s"
                s_sh = sub_f.render(sub, True, UI_TEXT_SHADOW)
                s_fg = sub_f.render(sub, True, (224, 214, 198))
                sx = panel_rect.centerx - s_fg.get_width() // 2
                sy = bar_rect.bottom + 10
                screen.blit(s_sh, (sx + 1, sy + 1))
                screen.blit(s_fg, (sx, sy))

        # 5. Telegraph Alert Badges & Fourth-Wall Looming Telegraph Preview
        if self.merged is not None and self.merged.is_alive():
            if self.merged.attack_phase in ("LIGHT_TELEGRAPH", "LIGHT_STRIKE") and not self.merged.light_resolved:
                t_ms = pygame.time.get_ticks() / 1000.0
                prog = min(1.0, self.merged.attack_timer / LIGHT_TELEGRAPH_DUR) if self.merged.attack_phase == "LIGHT_TELEGRAPH" else 1.0
                if _FourthWallAssets.light_swipe is not None:
                    sw = _FourthWallAssets.light_swipe
                    ghost_sc = 0.55 + prog * 0.55
                    ghost = pygame.transform.scale(sw, (int(sw.get_width() * ghost_sc), int(sw.get_height() * ghost_sc)))
                    ghost.set_alpha(int(38 + prog * 92))
                    grect = ghost.get_rect(center=(WIDTH // 2, HEIGHT // 2))
                    screen.blit(ghost, grect)
                pulse_rim = (248, 212, 118) if int(t_ms * 14) % 2 == 0 else (232, 96, 84)
                msg = "INCOMING SCREEN SLASH!   [ RIGHT CLICK ] TO BLOCK"
                fnt = get_font(15, bold=True)
                bw = fnt.size(msg)[0] + 40
                brect = pygame.Rect(WIDTH // 2 - bw // 2, 18, bw, 38)
                draw_ui_badge(screen, brect, label=msg, font=fnt, rim=pulse_rim, text_col=(255, 240, 204), align="center")
            elif self.merged.attack_phase == "HEAVY_TELEGRAPH":
                msg = "THE MERGED REACHES THROUGH THE GLASS!   PREPARE TO SPAM CLICK!"
                fnt = get_font(15, bold=True)
                bw = fnt.size(msg)[0] + 40
                brect = pygame.Rect(WIDTH // 2 - bw // 2, 18, bw, 38)
                draw_ui_badge(screen, brect, label=msg, font=fnt, rim=(132, 216, 102), text_col=(246, 238, 214), align="center")

        # 6. Elite Awakened Banner (briefly after Day 3 vessel bursts into The Merged)
        if self.intro_banner_timer > 0.0:
            alpha_f = min(1.0, self.intro_banner_timer / 0.55)
            bw, bh = 460, 74
            brect = pygame.Rect(WIDTH // 2 - bw // 2, 74, bw, bh)
            if alpha_f > 0.15:
                draw_ui_panel(screen, brect, rim=(196, 118, 96), inner=(84, 48, 46))
                tf = get_font(20, bold=True)
                sf = get_font(12, bold=True)
                t_txt = "ELITE AWAKENED  -  THE MERGED"
                s_txt = "[ RMB ] BLOCK LIGHT SLASH   |   [ SPAM LMB ] DEFY ARMS"
                t_sh = tf.render(t_txt, True, UI_TEXT_SHADOW)
                t_fg = tf.render(t_txt, True, (248, 224, 178))
                screen.blit(t_sh, (brect.centerx - t_fg.get_width() // 2 + 1, brect.top + 12 + 1))
                screen.blit(t_fg, (brect.centerx - t_fg.get_width() // 2, brect.top + 12))
                draw_ui_divider(screen, brect.left + 26, brect.right - 26, brect.top + 42, show_diamond=True)
                s_fg = sf.render(s_txt, True, (216, 208, 192))
                screen.blit(s_fg, (brect.centerx - s_fg.get_width() // 2, brect.top + 51))

        # 7. Crimson impact flash on unblocked hit
        if self.crimson_flash > 3.0:
            fl = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fl.fill((184, 34, 42, int(min(185, self.crimson_flash))))
            screen.blit(fl, (0, 0))
