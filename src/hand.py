import os
import json
import math

try:
    import pygame
except ImportError:
    pygame = None

from settings import ASSETS_DIR


DUAL_HAND_SPACING = 22.0
DUAL_HAND_BASE_SCALE = 0.88
DUAL_HAND_THRUST_PX = 17.0


def compute_aim_basis(mouse_pos, target_pos):
    """Return (fx, fy, px, py, base_angle, dist) for cursor aiming.

    (fx, fy) is the unit forward vector toward target_pos (defaulting to straight up).
    (px, py) is the perpendicular right-hand vector for parallel side-by-side fists.
    """
    dx = 0.0
    dy = 0.0
    dist = 0.0
    if target_pos is not None:
        dx = float(target_pos[0] - mouse_pos[0])
        dy = float(target_pos[1] - mouse_pos[1])
        dist = math.hypot(dx, dy)

    if dist > 1e-6:
        fx = dx / dist
        fy = dy / dist
        base_angle = -math.degrees(math.atan2(dy, dx)) - 90.0
    else:
        fx = 0.0
        fy = -1.0
        base_angle = 0.0

    # 90 degrees clockwise in screen space (Y down): right side of forward aim
    px = -fy
    py = fx
    return fx, fy, px, py, base_angle, dist


def compute_punch_envelope(progress):
    """Return (t, frame_idx, scale_mult) for a single punch strike."""
    p = max(0.0, min(1.0, float(progress)))
    if p < 0.35:
        u = p / 0.35
        t = 1.0 - (1.0 - u) ** 2
    else:
        t = 1.0 - ((p - 0.35) / 0.65)
    frame_idx = 1 if t >= 0.55 else 0
    scale_mult = 1.0 - (0.18 * t)
    return t, frame_idx, scale_mult


def compute_parallel_flurry_pose(phase, base_scale=DUAL_HAND_BASE_SCALE):
    """Compute one fist's parallel rapid-punch pose for cyclic phase in [0, 1)."""
    p = float(phase) % 1.0
    if p < 0.24:
        # Explosive forward snap from chambered back (-0.35) to full impact (+1.0)
        u = p / 0.24
        eased = 1.0 - (1.0 - u) ** 3
        thrust = -0.35 + 1.35 * eased
    elif p < 0.44:
        # Brief compressed impact hold at the target
        u = (p - 0.24) / 0.20
        thrust = 1.0 - 0.28 * u
    else:
        # Smooth chamber pullback while the parallel partner fist strikes
        u = (p - 0.44) / 0.56
        eased = u * u * (3.0 - 2.0 * u)
        thrust = 0.72 - 1.07 * eased

    pos_thrust = max(0.0, thrust)
    frame_idx = 1 if 0.16 <= p < 0.44 else 0
    scale = base_scale * (1.0 - 0.14 * pos_thrust)
    inward = pos_thrust * 0.24
    afterimage_alpha = int(round(84.0 * (thrust - 0.45) / 0.55)) if thrust > 0.45 else 0

    return {
        "thrust": thrust,
        "inward": inward,
        "frame_idx": frame_idx,
        "scale": scale,
        "afterimage_alpha": afterimage_alpha,
    }


def _default_anim_metadata():
    return {
        "frame_width": 72,
        "frame_height": 72,
        "animations": {
            "clench": {"row": 0, "frames": 4, "fps": 18},
            "point": {"row": 1, "frames": 2, "fps": 10},
            "punch": {"row": 2, "frames": 2, "fps": 16},
        },
    }


class PunchHand:
    def __init__(self, headless=False):
        meta_path = os.path.join(ASSETS_DIR, "cursor_hand_sheet.json")
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        else:
            meta = _default_anim_metadata()

        self.fw = meta["frame_width"]
        self.fh = meta["frame_height"]
        self.anims = {}
        self.anims_left = {}
        self.fps = {}
        self._frame_counts = {}

        if not headless and pygame is not None:
            sheet_path = os.path.join(ASSETS_DIR, meta["image"])
            sheet = pygame.image.load(sheet_path).convert_alpha()
            for name, info in meta["animations"].items():
                row = info["row"]
                self.fps[name] = info["fps"]
                self._frame_counts[name] = info["frames"]
                frames = [
                    sheet.subsurface((i * self.fw, row * self.fh, self.fw, self.fh)).copy()
                    for i in range(info["frames"])
                ]
                self.anims[name] = frames
                self.anims_left[name] = [pygame.transform.flip(fr, True, False) for fr in frames]
        else:
            for name, info in meta["animations"].items():
                self.fps[name] = info["fps"]
                self._frame_counts[name] = info["frames"]
                self.anims[name] = [None] * info["frames"]
                self.anims_left[name] = [None] * info["frames"]

        # Fingertip hotspot for the UI pointing pose (x=10.5, y=5.5 on 36x36 base grid)
        self.point_hotspot = (
            int(round(self.fw * 10.5 / 36.0)),
            int(round(self.fh * 5.5 / 36.0)),
        )

        self.mode = "ui"  # "ui" or "combat"
        self.punching = False
        self.timer = 0.0
        self.base_duration = self._frame_counts["punch"] / float(self.fps["punch"])
        self.duration = self.base_duration

        self.click_timer = 0.0
        self.click_duration = 1.0 / float(self.fps["point"])

        self.clench_frame = 0.0
        self.clench_hold = 0.0
        self.hovering_target = False
        self.impact_radius = 0
        self.flurry_jx = 0
        self.flurry_jy = 0

        # Rapid-punch dual parallel hands state
        self.rapid_rate = 0.0
        self.rapid_holding = False
        self.flurry_phase = 0.0
        self.flurry_blend = 0.0
        self.dual_active = [False, False]
        self.dual_timers = [0.0, 0.0]
        self.dual_durations = [self.base_duration, self.base_duration]
        self.dual_jitter = [(0, 0), (0, 0)]
        self._next_dual_hand = 0

        # Right-click Guard / Block stance & Fourth-Wall Stun feedback
        self.blocking = False
        self.block_blend = 0.0
        self.block_parry_timer = 0.0
        self.stun_timer = 0.0

    def is_dual_hands(self):
        return self.mode == "combat" and self.rapid_rate > 0.0

    def is_rapid_flurry(self):
        return self.is_dual_hands() and (self.rapid_holding or self.flurry_blend > 0.02)

    def _mouse_pressed(self):
        if pygame is None:
            return False
        try:
            return bool(pygame.mouse.get_pressed()[0])
        except Exception:
            return False

    def set_mode(self, mode):
        if self.mode == mode:
            return
        self.mode = mode
        if mode == "ui":
            self.punching = False
            self.timer = 0.0
            self.clench_frame = 0.0
            self.clench_hold = 0.0
            self.rapid_holding = False
            self.flurry_blend = 0.0
            self.dual_active = [False, False]
            self.dual_timers = [0.0, 0.0]
            self.dual_jitter = [(0, 0), (0, 0)]
            self.blocking = False
            self.block_blend = 0.0
            self.block_parry_timer = 0.0
            self.stun_timer = 0.0
        else:
            self.click_timer = 0.0

    def set_blocking(self, blocking):
        self.blocking = bool(blocking) and self.mode == "combat" and self.stun_timer <= 0.0

    def trigger_block_parry(self):
        self.block_parry_timer = 0.34

    def trigger_stun(self, duration=0.65):
        self.stun_timer = max(self.stun_timer, float(duration))
        self.blocking = False
        self.rapid_holding = False

    def is_stunned(self):
        return self.stun_timer > 0.0

    def click(self):
        self.click_timer = self.click_duration

    def punch(self, rapid_rate=0.0, flurry_jitter=(0, 0)):
        if self.mode == "ui":
            self.click()
            return

        if rapid_rate > 0.0:
            self.rapid_rate = float(rapid_rate)

        self.punching = True
        self.timer = 0.0
        if self.rapid_rate > 0.0:
            dur = max(0.055, min(self.base_duration, 0.90 / self.rapid_rate))
            self.duration = dur
            idx = self._next_dual_hand
            self._next_dual_hand = 1 - idx
            self.dual_active[idx] = True
            self.dual_timers[idx] = 0.0
            self.dual_durations[idx] = dur
            self.dual_jitter[idx] = flurry_jitter
        else:
            self.duration = self.base_duration
            self.flurry_jx, self.flurry_jy = flurry_jitter

        self.clench_frame = float(self._frame_counts["clench"] - 1)
        self.clench_hold = 0.14

    def update(self, dt, hovering_target=False, impact_radius=0, rapid_rate=0.0, rapid_holding=False):
        self.hovering_target = hovering_target
        self.impact_radius = impact_radius
        self.rapid_rate = max(0.0, float(rapid_rate))

        if self.click_timer > 0.0:
            self.click_timer = max(0.0, self.click_timer - dt)
        if self.block_parry_timer > 0.0:
            self.block_parry_timer = max(0.0, self.block_parry_timer - dt)
        if self.stun_timer > 0.0:
            self.stun_timer = max(0.0, self.stun_timer - dt)
            if self.stun_timer > 0.0:
                self.blocking = False

        if self.mode == "ui":
            self.rapid_holding = False
            self.flurry_blend = 0.0
            self.blocking = False
            self.block_blend = 0.0
            return

        if self.blocking:
            self.block_blend = min(1.0, self.block_blend + dt * 16.0)
        else:
            self.block_blend = max(0.0, self.block_blend - dt * 12.0)

        self.rapid_holding = bool(rapid_holding and self.rapid_rate > 0.0 and not self.blocking and self.stun_timer <= 0.0)
        max_idx = float(self._frame_counts["clench"] - 1)

        if self.rapid_rate > 0.0:
            for i in (0, 1):
                if self.dual_active[i]:
                    self.dual_timers[i] += dt
                    if self.dual_timers[i] >= self.dual_durations[i]:
                        self.dual_active[i] = False
                        self.dual_timers[i] = 0.0
                        self.dual_jitter[i] = (0, 0)

            if self.rapid_holding:
                self.flurry_blend = min(1.0, self.flurry_blend + dt * 14.0)
                # 0.5 full L+R cycles per second per unit rapid_rate => rapid_rate impacts/sec total
                self.flurry_phase = (self.flurry_phase + dt * self.rapid_rate * 0.5) % 1.0
                self.clench_frame = max_idx
                self.clench_hold = 0.14
            else:
                self.flurry_blend = max(0.0, self.flurry_blend - dt * 10.0)
                if self.flurry_blend > 0.01:
                    self.flurry_phase = (self.flurry_phase + dt * self.rapid_rate * 0.32) % 1.0

            self.punching = self.rapid_holding or self.dual_active[0] or self.dual_active[1]
            if not self.punching:
                if self.clench_hold > 0.0:
                    self.clench_hold = max(0.0, self.clench_hold - dt)
                rate = float(self.fps["clench"])
                want_clench = hovering_target or self.clench_hold > 0.0 or self._mouse_pressed()
                if want_clench:
                    self.clench_frame = min(max_idx, self.clench_frame + rate * dt)
                else:
                    self.clench_frame = max(0.0, self.clench_frame - rate * dt)
            return

        # Single-hand combat mode (Rapid Punch not unlocked)
        self.flurry_blend = 0.0
        self.dual_active = [False, False]
        self.dual_timers = [0.0, 0.0]

        if self.punching:
            self.timer += dt
            if self.timer >= self.duration:
                self.punching = False
                self.timer = 0.0
                self.flurry_jx = 0
                self.flurry_jy = 0
            return

        if self.clench_hold > 0.0:
            self.clench_hold = max(0.0, self.clench_hold - dt)

        rate = float(self.fps["clench"])
        want_clench = hovering_target or self.clench_hold > 0.0 or self._mouse_pressed()
        if want_clench:
            self.clench_frame = min(max_idx, self.clench_frame + rate * dt)
        else:
            self.clench_frame = max(0.0, self.clench_frame - rate * dt)

    def get_render_poses(self, mouse_pos, target_pos=None):
        """Return render descriptors for the combat cursor (1 hand or 2 parallel hands)."""
        fx, fy, px, py, base_angle, dist = compute_aim_basis(mouse_pos, target_pos)

        if not self.is_dual_hands():
            scale = 1.0
            offset_x = 0.0
            offset_y = 0.0
            if self.punching:
                progress = min(1.0, self.timer / max(1e-6, self.duration))
                t, frame_idx, scale = compute_punch_envelope(progress)
                anim = "punch"
                if dist > 0.0:
                    offset_x = fx * 10.0 * t
                    offset_y = fy * 10.0 * t
            else:
                max_idx = self._frame_counts["clench"] - 1
                frame_idx = max(0, min(max_idx, int(round(self.clench_frame))))
                anim = "clench"

            return [
                {
                    "side": "single",
                    "anim": anim,
                    "frame_idx": frame_idx,
                    "center": (
                        mouse_pos[0] + offset_x + self.flurry_jx,
                        mouse_pos[1] + offset_y + self.flurry_jy,
                    ),
                    "angle": base_angle,
                    "scale": scale,
                    "thrust": 0.0,
                    "afterimage_alpha": 0,
                    "afterimage_center": None,
                }
            ]

        poses = []
        clench_max = self._frame_counts["clench"] - 1
        clench_idx = max(0, min(clench_max, int(round(self.clench_frame))))

        for idx, (side_name, side_sign, phase_offset) in enumerate(
            (("left", -1.0, 0.0), ("right", 1.0, 0.5))
        ):
            if self.flurry_blend > 0.02:
                # Repeated parallel alternating flurry while holding rapid punch
                fl = compute_parallel_flurry_pose(
                    self.flurry_phase + phase_offset, base_scale=DUAL_HAND_BASE_SCALE
                )
                blend = self.flurry_blend
                thrust = fl["thrust"] * blend
                inward = fl["inward"] * blend
                anim = "punch"
                frame_idx = fl["frame_idx"]
                scale = DUAL_HAND_BASE_SCALE + (fl["scale"] - DUAL_HAND_BASE_SCALE) * blend
                after_alpha = int(round(fl["afterimage_alpha"] * blend))
            elif self.dual_active[idx]:
                # Individual alternating fist strike on single click
                progress = min(1.0, self.dual_timers[idx] / max(1e-6, self.dual_durations[idx]))
                t, frame_idx, env_scale = compute_punch_envelope(progress)
                thrust = t * 0.85
                inward = t * 0.20
                anim = "punch"
                scale = DUAL_HAND_BASE_SCALE * env_scale
                after_alpha = int(round(56.0 * max(0.0, t - 0.45) / 0.55)) if t > 0.45 else 0
            else:
                # Idle / ready parallel fists (slight brace recoil if the partner fist is punching)
                partner_active = self.dual_active[1 - idx]
                thrust = -0.18 if partner_active else 0.0
                inward = 0.0
                anim = "clench"
                frame_idx = clench_idx
                scale = DUAL_HAND_BASE_SCALE
                after_alpha = 0

            jx, jy = self.dual_jitter[idx]
            lat = side_sign * DUAL_HAND_SPACING * (1.0 - inward)
            fwd = thrust * DUAL_HAND_THRUST_PX
            cx = mouse_pos[0] + px * lat + fx * fwd + jx * 0.55
            cy = mouse_pos[1] + py * lat + fy * fwd + jy * 0.55

            after_center = None
            if after_alpha > 4:
                after_center = (cx - fx * 9.0, cy - fy * 9.0)

            poses.append(
                {
                    "side": side_name,
                    "anim": anim,
                    "frame_idx": frame_idx,
                    "center": (cx, cy),
                    "angle": base_angle,
                    "scale": scale,
                    "thrust": thrust,
                    "afterimage_alpha": after_alpha,
                    "afterimage_center": after_center,
                }
            )

        return poses

    def draw(self, screen, mouse_pos, target_pos=None):
        if self.mode == "ui":
            pressed = self.click_timer > 0.0 or self._mouse_pressed()
            frame = self.anims["point"][1 if pressed else 0]
            hx, hy = self.point_hotspot
            screen.blit(frame, (mouse_pos[0] - hx, mouse_pos[1] - hy))
            return

        if self.impact_radius > 0:
            ring_r = 22 + self.impact_radius
            ring_surf = pygame.Surface((ring_r * 2 + 6, ring_r * 2 + 6), pygame.SRCALPHA)
            rc = ring_r + 3
            ring_alpha = 95 if (self.hovering_target or self.punching) else 46
            ring_col = (238, 124, 92, ring_alpha) if self.hovering_target else (228, 194, 138, ring_alpha)
            pygame.draw.circle(ring_surf, (24, 12, 12, ring_alpha // 2), (rc, rc), ring_r + 1, 3)
            pygame.draw.circle(ring_surf, ring_col, (rc, rc), ring_r, 2)
            screen.blit(ring_surf, (mouse_pos[0] - rc, mouse_pos[1] - rc))

        # Draw crisp right-click Guard / Block ward shield around the braced hand(s)
        if self.block_blend > 0.04 or self.block_parry_timer > 0.0:
            ward_r = int(42 + self.block_parry_timer * 48)
            ws = ward_r * 2 + 16
            wc = ws // 2
            ward_surf = pygame.Surface((ws, ws), pygame.SRCALPHA)
            parry_boost = min(1.0, self.block_parry_timer / 0.34)
            alpha = int(min(235, 165 * self.block_blend + 150 * parry_boost))
            rim_col = (255, 246, 206, alpha) if parry_boost > 0.1 else (228, 194, 126, alpha)
            fill_col = (212, 174, 96, int(alpha * 0.22))
            pygame.draw.circle(ward_surf, fill_col, (wc, wc), ward_r - 3)
            pygame.draw.circle(ward_surf, (10, 8, 12, alpha), (wc, wc), ward_r + 2, 4)
            pygame.draw.circle(ward_surf, rim_col, (wc, wc), ward_r, 3)
            pygame.draw.circle(ward_surf, (132, 102, 64, int(alpha * 0.85)), (wc, wc), ward_r - 7, 1)
            # Four cardinal brass guard ticks
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                p1 = (wc + dx * (ward_r - 6), wc + dy * (ward_r - 6))
                p2 = (wc + dx * (ward_r + 4), wc + dy * (ward_r + 4))
                pygame.draw.line(ward_surf, rim_col, p1, p2, 3)
            screen.blit(ward_surf, (int(mouse_pos[0] - wc), int(mouse_pos[1] - wc)))

        poses = self.get_render_poses(mouse_pos, target_pos)
        # Draw the striking (further forward) fist on top of the chambering fist
        poses.sort(key=lambda item: item["thrust"])

        stun_jx = 0
        if self.stun_timer > 0.0:
            stun_jx = int(math.sin(self.stun_timer * 58.0) * 6.0)

        for pose in poses:
            bank = self.anims_left if pose["side"] == "left" else self.anims
            anim_name = "clench" if self.block_blend > 0.35 else pose["anim"]
            frame_idx = 0 if self.block_blend > 0.35 else pose["frame_idx"]
            frame = bank[anim_name][frame_idx]
            surf = frame
            scale = pose["scale"] * (1.0 + 0.10 * self.block_blend)
            if abs(scale - 1.0) > 1e-3:
                w = max(1, int(self.fw * scale))
                h = max(1, int(self.fh * scale))
                surf = pygame.transform.scale(surf, (w, h))
            angle = pose["angle"] * (1.0 - self.block_blend)
            surf = pygame.transform.rotate(surf, angle)

            if pose["afterimage_alpha"] > 4 and pose["afterimage_center"] is not None:
                ghost = surf.copy()
                ghost.set_alpha(pose["afterimage_alpha"])
                g_rect = ghost.get_rect(
                    center=(int(round(pose["afterimage_center"][0])), int(round(pose["afterimage_center"][1])))
                )
                screen.blit(ghost, g_rect)

            rect = surf.get_rect(
                center=(int(round(pose["center"][0])) + stun_jx, int(round(pose["center"][1])))
            )
            screen.blit(surf, rect)