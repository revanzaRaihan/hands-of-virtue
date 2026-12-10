"""Celebratory unlock highlight modal showing cursor/ability transformations."""

import json
import math
import os

try:
    import pygame
except ImportError:
    pygame = None

from audio import audio
from fonts import get_font
from hand import compute_parallel_flurry_pose, compute_punch_envelope
from settings import ASSETS_DIR, GOLD_COLOR, HEIGHT, TEXT_COLOR, WIDTH

# Choreographed 1-hand -> 2-parallel-hands showcase timeline (seconds)
STAGE_SINGLE_END = 0.72
STAGE_CHARGE_END = 1.16
STAGE_SPLIT_END = 1.72
STAGE_CYCLE_DURATION = 5.60

SHOWCASE_SPLIT_OFFSET = 46.0
SHOWCASE_SINGLE_SCALE = 1.65
SHOWCASE_DUAL_SCALE = 1.46
SHOWCASE_THRUST_PX = 26.0
DISMISS_LOCKOUT_SEC = 0.55


def compute_dual_unlock_stage(elapsed, cycle_duration=STAGE_CYCLE_DURATION):
    """Compute pure animation state for the 1-hand -> 2-parallel-hands highlight.

    Returns a dict describing:
      - phase: "SINGLE" | "CHARGE" | "SPLIT" | "FLURRY"
      - cycle_index: int (0 for first playthrough)
      - hands: list of 1 or 2 hand pose dicts (side, anim, frame_idx, dx, dy, scale, afterimage_alpha)
      - badge_text: stage label shown inside the showcase
      - flash_alpha: 0..255 burst overlay at the split instant
      - ring_progress: float in [0, 1] or None for shockwave ring
      - charge_progress: float in [0, 1] or None for gathering energy ring
    """
    t_total = max(0.0, float(elapsed))
    cycle_index = int(t_total // cycle_duration)
    t = t_total % cycle_duration

    if t < STAGE_SINGLE_END:
        # 1 single hand demonstrating a standard single punch
        p = t / STAGE_SINGLE_END
        # Throw one crisp punch between p=0.22 and p=0.78
        if 0.22 <= p <= 0.78:
            punch_prog = (p - 0.22) / 0.56
            env_t, frame_idx, scale_mult = compute_punch_envelope(punch_prog)
            anim = "punch"
            dy = -env_t * 20.0
            scale = SHOWCASE_SINGLE_SCALE * scale_mult
        else:
            anim = "clench"
            frame_idx = 3
            dy = math.sin(p * math.tau) * 3.0
            scale = SHOWCASE_SINGLE_SCALE

        return {
            "phase": "SINGLE",
            "cycle_index": cycle_index,
            "badge_text": "BEFORE:  SINGLE HAND",
            "flash_alpha": 0,
            "ring_progress": None,
            "charge_progress": None,
            "hands": [
                {
                    "side": "right",
                    "anim": anim,
                    "frame_idx": frame_idx,
                    "dx": 0.0,
                    "dy": dy,
                    "scale": scale,
                    "afterimage_alpha": 0,
                }
            ],
        }

    if t < STAGE_CHARGE_END:
        # Energy gathers around the single fist before splitting into two
        u = (t - STAGE_SINGLE_END) / (STAGE_CHARGE_END - STAGE_SINGLE_END)
        shake = (2.0 + 4.5 * u) * math.sin(u * 44.0)
        scale = SHOWCASE_SINGLE_SCALE * (1.0 + 0.14 * (u ** 2))
        flash = int(round(110.0 * (u ** 3)))
        return {
            "phase": "CHARGE",
            "cycle_index": cycle_index,
            "badge_text": "AWAKENING...",
            "flash_alpha": flash,
            "ring_progress": None,
            "charge_progress": u,
            "hands": [
                {
                    "side": "right",
                    "anim": "punch",
                    "frame_idx": 1 if u > 0.65 else 0,
                    "dx": shake,
                    "dy": -u * 5.0,
                    "scale": scale,
                    "afterimage_alpha": 0,
                }
            ],
        }

    if t < STAGE_SPLIT_END:
        # Dramatic burst: 1 hand splits outward into 2 mirrored parallel hands
        u = (t - STAGE_CHARGE_END) / (STAGE_SPLIT_END - STAGE_CHARGE_END)
        # Ease-out back overshoot for tactile spring feel
        c1 = 1.70158
        c3 = c1 + 1.0
        overshoot = 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)
        sep = SHOWCASE_SPLIT_OFFSET * max(0.0, overshoot)
        scale = SHOWCASE_SINGLE_SCALE + (SHOWCASE_DUAL_SCALE - SHOWCASE_SINGLE_SCALE) * min(1.0, u * 1.3)
        flash = int(round(max(0.0, 215.0 * (1.0 - u * 2.1))))
        trail_alpha = int(round(max(0.0, 105.0 * (1.0 - u))))

        return {
            "phase": "SPLIT",
            "cycle_index": cycle_index,
            "badge_text": "EVOLVED:  DUAL PARALLEL HANDS!",
            "flash_alpha": flash,
            "ring_progress": min(1.0, u * 1.15),
            "charge_progress": None,
            "hands": [
                {
                    "side": "left",
                    "anim": "punch",
                    "frame_idx": 1 if u < 0.35 else 0,
                    "dx": -sep,
                    "dy": -6.0 * (1.0 - u),
                    "scale": scale,
                    "afterimage_alpha": trail_alpha,
                },
                {
                    "side": "right",
                    "anim": "punch",
                    "frame_idx": 1 if u < 0.35 else 0,
                    "dx": sep,
                    "dy": -6.0 * (1.0 - u),
                    "scale": scale,
                    "afterimage_alpha": trail_alpha,
                },
            ],
        }

    # Continuous alternating parallel rapid-punch barrage (exact 4.8/s Rapid Punch cadence)
    flurry_t = t - STAGE_SPLIT_END
    flurry_phase = (flurry_t * 4.8 * 0.5) % 1.0
    hands = []
    for side_name, side_sign, p_off in (("left", -1.0, 0.0), ("right", 1.0, 0.5)):
        fl = compute_parallel_flurry_pose(flurry_phase + p_off, base_scale=SHOWCASE_DUAL_SCALE)
        dx = side_sign * SHOWCASE_SPLIT_OFFSET * (1.0 - fl["inward"] * 0.65)
        dy = -fl["thrust"] * SHOWCASE_THRUST_PX
        hands.append(
            {
                "side": side_name,
                "anim": "punch",
                "frame_idx": fl["frame_idx"],
                "dx": dx,
                "dy": dy,
                "scale": fl["scale"],
                "afterimage_alpha": fl["afterimage_alpha"],
            }
        )

    return {
        "phase": "FLURRY",
        "cycle_index": cycle_index,
        "badge_text": "HOLD CLICK:  RAPID PARALLEL PUNCH!",
        "flash_alpha": 0,
        "ring_progress": None,
        "charge_progress": None,
        "hands": hands,
    }


class UnlockHighlightPopup:
    """Modal showcase spotlighting a newly unlocked transformative skill."""

    def __init__(self, headless=False):
        self.active = False
        self.kind = None
        self.elapsed = 0.0
        self._split_sfx_played = False
        self.btn_hovered = False
        self._prev_btn_hovered = False

        self.panel_w = 540
        self.panel_h = 418
        self.panel_rect = (
            pygame.Rect((WIDTH - self.panel_w) // 2, (HEIGHT - self.panel_h) // 2, self.panel_w, self.panel_h)
            if pygame is not None
            else None
        )
        self.btn_rect = (
            pygame.Rect(WIDTH // 2 - 110, (HEIGHT + self.panel_h) // 2 - 58, 220, 38)
            if pygame is not None
            else None
        )

        self.anims = {}
        self.anims_left = {}
        self.fw = 72
        self.fh = 72

        if not headless and pygame is not None:
            self._load_hand_sprites()
            self.tag_font = get_font(13, bold=True)
            self.title_font = get_font(28, bold=True)
            self.badge_font = get_font(13, bold=True)
            self.body_font = get_font(15, bold=True)
            self.hint_font = get_font(14, bold=True)
            self.btn_font = get_font(16, bold=True)

    def _load_hand_sprites(self):
        meta_path = os.path.join(ASSETS_DIR, "cursor_hand_sheet.json")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        sheet_path = os.path.join(ASSETS_DIR, meta["image"])
        sheet = pygame.image.load(sheet_path).convert_alpha()
        self.fw = meta["frame_width"]
        self.fh = meta["frame_height"]
        for name, info in meta["animations"].items():
            row = info["row"]
            frames = [
                sheet.subsurface((i * self.fw, row * self.fh, self.fw, self.fh)).copy()
                for i in range(info["frames"])
            ]
            self.anims[name] = frames
            self.anims_left[name] = [pygame.transform.flip(fr, True, False) for fr in frames]

    def open(self, kind="dual_hands"):
        self.active = True
        self.kind = kind
        self.elapsed = 0.0
        self._split_sfx_played = False
        self.btn_hovered = False
        self._prev_btn_hovered = False

    def close(self):
        self.active = False
        self.kind = None
        self.btn_hovered = False
        self._prev_btn_hovered = False

    def can_dismiss(self):
        return self.active and self.elapsed >= DISMISS_LOCKOUT_SEC

    def update(self, dt, mouse_pos=None):
        if not self.active:
            return
        prev_stage = compute_dual_unlock_stage(self.elapsed)
        self.elapsed += min(dt, 0.05)
        cur_stage = compute_dual_unlock_stage(self.elapsed)

        # Trigger celebratory chime once right when the 1 hand splits into 2
        if (
            not self._split_sfx_played
            and cur_stage["cycle_index"] == 0
            and cur_stage["phase"] == "SPLIT"
            and prev_stage["phase"] != "SPLIT"
        ):
            self._split_sfx_played = True
            audio.play("shiny_chime")

        if mouse_pos is not None and self.btn_rect is not None and self.can_dismiss():
            self.btn_hovered = self.btn_rect.collidepoint(mouse_pos)
            if self.btn_hovered and not self._prev_btn_hovered:
                audio.play_hover()
            self._prev_btn_hovered = self.btn_hovered
        else:
            self.btn_hovered = False
            self._prev_btn_hovered = False

    def handle_event(self, event):
        if not self.active:
            return None
        if not self.can_dismiss():
            return "CONSUMED"
        if pygame is None:
            return "CONSUMED"

        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_SPACE,
            pygame.K_RETURN,
            pygame.K_ESCAPE,
        ):
            audio.play_confirm()
            self.close()
            return "DISMISSED"

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            audio.play_confirm()
            self.close()
            return "DISMISSED"

        return "CONSUMED"

    def draw(self, screen):
        if not self.active or pygame is None:
            return

        enter_t = min(1.0, self.elapsed / 0.24)
        eased_in = 1.0 - (1.0 - enter_t) ** 3

        # Soft dark backdrop dim
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 6, 10, int(round(205 * eased_in))))
        screen.blit(dim, (0, 0))

        # Main modal panel with crisp RPG triple-bevel frame
        px, py, pw, ph = self.panel_rect
        y_slide = int(round((1.0 - eased_in) * 28.0))
        rect = pygame.Rect(px, py + y_slide, pw, ph)

        pygame.draw.rect(screen, (6, 4, 8), rect.inflate(8, 8), border_radius=10)
        panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (24, 17, 19, 246), (0, 0, rect.w, rect.h), border_radius=8)
        # Subtle warm top bevel highlight
        pygame.draw.line(panel, (124, 92, 56, 150), (10, 3), (rect.w - 11, 3), 2)
        screen.blit(panel, rect.topleft)
        pygame.draw.rect(screen, (214, 172, 88), rect, width=2, border_radius=8)
        pygame.draw.rect(screen, (94, 68, 42), rect.inflate(-8, -8), width=1, border_radius=6)

        # Header
        tag = self.tag_font.render("NEW TECHNIQUE AWAKENED", True, (222, 192, 134))
        screen.blit(tag, (rect.centerx - tag.get_width() // 2, rect.y + 18))

        title_str = "RAPID PUNCH"
        t_shad = self.title_font.render(title_str, True, (10, 6, 8))
        t_txt = self.title_font.render(title_str, True, GOLD_COLOR)
        tx = rect.centerx - t_txt.get_width() // 2
        ty = rect.y + 38
        screen.blit(t_shad, (tx + 2, ty + 2))
        screen.blit(t_txt, (tx, ty))

        # Center animated showcase stage
        stage_rect = pygame.Rect(rect.x + 34, rect.y + 82, rect.w - 68, 196)
        self._draw_dual_hands_stage(screen, stage_rect)

        # Explanation lines
        l1 = self.body_font.render("Your cursor evolves from 1 Hand into 2 Parallel Fists!", True, TEXT_COLOR)
        l2 = self.hint_font.render("Hold Left Click in battle to punch repeatedly nonstop.", True, (244, 214, 128))
        screen.blit(l1, (rect.centerx - l1.get_width() // 2, stage_rect.bottom + 14))
        screen.blit(l2, (rect.centerx - l2.get_width() // 2, stage_rect.bottom + 38))

        # Dismiss button
        btn = pygame.Rect(self.btn_rect.x, self.btn_rect.y + y_slide, self.btn_rect.w, self.btn_rect.h)
        ready = self.can_dismiss()
        pygame.draw.rect(screen, (10, 8, 10), btn.inflate(4, 4), border_radius=6)
        bsurf = pygame.Surface((btn.w, btn.h), pygame.SRCALPHA)
        if not ready:
            bg = (46, 36, 32, 190)
            border = (118, 96, 68)
            txt_col = (164, 148, 126)
        elif self.btn_hovered:
            bg = (64, 118, 66, 245)
            border = (255, 236, 138)
            txt_col = (255, 250, 224)
        else:
            bg = (42, 86, 48, 236)
            border = (182, 226, 126)
            txt_col = (238, 250, 224)
        pygame.draw.rect(bsurf, bg, (0, 0, btn.w, btn.h), border_radius=5)
        screen.blit(bsurf, btn.topleft)
        pygame.draw.rect(screen, border, btn, width=2, border_radius=5)

        b_str = "GOT IT!  [SPACE]"
        b_shad = self.btn_font.render(b_str, True, (10, 12, 10))
        b_txt = self.btn_font.render(b_str, True, txt_col)
        bx = btn.centerx - b_txt.get_width() // 2
        by = btn.centery - b_txt.get_height() // 2 + 1
        screen.blit(b_shad, (bx + 1, by + 1))
        screen.blit(b_txt, (bx, by))

    def _draw_dual_hands_stage(self, screen, stage_rect):
        stage = compute_dual_unlock_stage(self.elapsed)
        surf = pygame.Surface((stage_rect.w, stage_rect.h), pygame.SRCALPHA)
        cx = stage_rect.w // 2
        cy = stage_rect.h // 2 + 12

        # Dark stage interior
        pygame.draw.rect(surf, (15, 11, 15, 245), (0, 0, stage_rect.w, stage_rect.h), border_radius=6)

        # Rotating golden sunburst rays behind the fists
        ray_count = 10
        ray_spin = self.elapsed * (0.95 if stage["phase"] in ("SPLIT", "FLURRY") else 0.40)
        ray_alpha = 26 if stage["phase"] in ("SPLIT", "FLURRY") else 16
        for i in range(ray_count):
            a0 = ray_spin + (i * math.tau / ray_count)
            a1 = a0 + 0.19
            r_len = 240.0
            pts = [
                (cx, cy),
                (cx + math.cos(a0) * r_len, cy + math.sin(a0) * r_len),
                (cx + math.cos(a1) * r_len, cy + math.sin(a1) * r_len),
            ]
            pygame.draw.polygon(surf, (255, 212, 92, ray_alpha), pts)

        # Soft pedestal glow under the hands
        ped_w = 180 if len(stage["hands"]) > 1 else 104
        pygame.draw.ellipse(surf, (255, 200, 86, 30), (cx - ped_w // 2, cy + 28, ped_w, 34))

        # Gathering charge ring before split
        if stage["charge_progress"] is not None:
            u = stage["charge_progress"]
            cr = max(14, int(round(88 - 54 * u)))
            ca = int(round(80 + 150 * u))
            pygame.draw.circle(surf, (255, 224, 116, ca), (cx, cy), cr, 3)

        # Expanding golden shockwave ring on split
        if stage["ring_progress"] is not None:
            rp = stage["ring_progress"]
            rr = int(round(18 + 118 * (1.0 - (1.0 - rp) ** 2)))
            ra = int(round(max(0.0, 235.0 * (1.0 - rp))))
            if ra > 4:
                pygame.draw.circle(surf, (255, 228, 128, ra), (cx, cy), rr, 4)
                if rr > 14:
                    pygame.draw.circle(surf, (255, 190, 74, ra // 2), (cx, cy), rr - 10, 2)

        # Draw hands (with optional motion/split afterimages)
        for h in sorted(stage["hands"], key=lambda item: -item["dy"]):
            bank = self.anims_left if h["side"] == "left" else self.anims
            frame = bank[h["anim"]][h["frame_idx"]]
            w = max(1, int(round(self.fw * h["scale"])))
            h_px = max(1, int(round(self.fh * h["scale"])))
            scaled = pygame.transform.scale(frame, (w, h_px))

            hx = int(round(cx + h["dx"]))
            hy = int(round(cy + h["dy"]))

            if h["afterimage_alpha"] > 4:
                ghost = scaled.copy()
                ghost.set_alpha(h["afterimage_alpha"])
                if stage["phase"] == "SPLIT":
                    gx = int(round(cx + h["dx"] * 0.55))
                    gy = hy + 4
                else:
                    gx = hx
                    gy = hy + 13
                surf.blit(ghost, ghost.get_rect(center=(gx, gy)))

            surf.blit(scaled, scaled.get_rect(center=(hx, hy)))

            # Tiny golden impact spark above a striking fist during FLURRY
            if stage["phase"] == "FLURRY" and h["frame_idx"] == 1:
                sy = hy - int(h_px * 0.44)
                pygame.draw.line(surf, (255, 236, 146, 210), (hx - 10, sy - 4), (hx - 4, sy + 2), 2)
                pygame.draw.line(surf, (255, 236, 146, 210), (hx + 10, sy - 4), (hx + 4, sy + 2), 2)
                pygame.draw.line(surf, (255, 248, 200, 230), (hx, sy - 9), (hx, sy - 1), 2)

        # Subtle floating golden motes
        for i in range(8):
            mx = int((cx - 170) + ((i * 53 + self.elapsed * 18) % 340))
            my = int(stage_rect.h - ((i * 31 + self.elapsed * (28 + (i % 3) * 10)) % stage_rect.h))
            ma = 120 + int(60 * math.sin(self.elapsed * 4.0 + i))
            pygame.draw.rect(surf, (255, 224, 126, ma), (mx, my, 3, 3))

        # Split flash wash
        if stage["flash_alpha"] > 2:
            flash_surf = pygame.Surface((stage_rect.w, stage_rect.h), pygame.SRCALPHA)
            flash_surf.fill((255, 240, 178, min(255, stage["flash_alpha"])))
            surf.blit(flash_surf, (0, 0))

        # Stage caption pill at top of stage
        badge_col = GOLD_COLOR if stage["phase"] in ("SPLIT", "FLURRY") else (228, 214, 186)
        b_surf = self.badge_font.render(stage["badge_text"], True, badge_col)
        bw = b_surf.get_width() + 20
        bh = 22
        brect = pygame.Rect(cx - bw // 2, 10, bw, bh)
        pygame.draw.rect(surf, (24, 18, 20, 215), brect, border_radius=4)
        pygame.draw.rect(
            surf,
            (218, 176, 86, 210) if stage["phase"] in ("SPLIT", "FLURRY") else (126, 102, 74, 190),
            brect,
            width=1,
            border_radius=4,
        )
        surf.blit(b_surf, (brect.centerx - b_surf.get_width() // 2, brect.centery - b_surf.get_height() // 2 + 1))

        screen.blit(surf, stage_rect.topleft)
        pygame.draw.rect(screen, (158, 122, 68), stage_rect, width=2, border_radius=6)
