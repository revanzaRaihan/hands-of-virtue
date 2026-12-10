"""Persistent user settings and dark-fantasy RPG Settings Menu (Start Screen & In-Game)."""

import json
import math
import os

try:
    import pygame
except ImportError:  # Allows pure-logic unit tests without pygame installed
    pygame = None

from settings import WIDTH, HEIGHT, MASTER_VOLUME, BGM_VOLUME, SFX_VOLUME, GOLD_COLOR, PASS_COLOR, FAIL_COLOR, TEXT_COLOR
from audio import audio

USER_SETTINGS_PATH = os.path.join(os.path.dirname(__file__), "..", "user_settings.json")


def _clamp01(val):
    try:
        f = float(val)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(f) or math.isinf(f):
        return 0.0
    return max(0.0, min(1.0, round(f, 2)))


class UserSettings:
    """Stores, validates, applies, and persists player settings."""

    def __init__(self, path=USER_SETTINGS_PATH):
        self.path = path
        self.reset_defaults(save=False)

    def reset_defaults(self, save=True):
        self.master_volume = _clamp01(MASTER_VOLUME)
        self.bgm_volume = _clamp01(BGM_VOLUME)
        self.sfx_volume = _clamp01(SFX_VOLUME)
        self.muted = False
        self.screen_shake = True
        self.fullscreen = False
        if save:
            self.save()

    def to_dict(self):
        return {
            "master_volume": self.master_volume,
            "bgm_volume": self.bgm_volume,
            "sfx_volume": self.sfx_volume,
            "muted": self.muted,
            "screen_shake": self.screen_shake,
            "fullscreen": self.fullscreen,
        }

    def load(self):
        if not self.path or not os.path.exists(self.path):
            return False
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False
        except Exception:
            return False

        if "master_volume" in data:
            self.master_volume = _clamp01(data["master_volume"])
        if "bgm_volume" in data:
            self.bgm_volume = _clamp01(data["bgm_volume"])
        if "sfx_volume" in data:
            self.sfx_volume = _clamp01(data["sfx_volume"])
        if "muted" in data:
            self.muted = bool(data["muted"])
        if "screen_shake" in data:
            self.screen_shake = bool(data["screen_shake"])
        if "fullscreen" in data:
            self.fullscreen = bool(data["fullscreen"])
        return True

    def save(self):
        if not self.path:
            return False
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.to_dict(), f, indent=2)
            return True
        except Exception:
            return False

    def apply_to_audio(self, audio_mgr=None):
        mgr = audio_mgr or audio
        mgr.set_master_volume(self.master_volume)
        mgr.set_bgm_volume(self.bgm_volume)
        mgr.set_sfx_volume(self.sfx_volume)
        mgr.set_muted(self.muted)

    def sync_from_audio(self, audio_mgr=None, save=True):
        mgr = audio_mgr or audio
        self.master_volume = _clamp01(mgr.master_volume)
        self.bgm_volume = _clamp01(mgr.bgm_volume)
        self.sfx_volume = _clamp01(mgr.sfx_volume)
        self.muted = bool(mgr.muted)
        if save:
            self.save()


def draw_gear_icon(screen, cx, cy, color=(236, 214, 162), outline=(18, 12, 12)):
    """Draw a crisp pixel-styled 8-tooth gear emblem centered at (cx, cy)."""
    for angle_deg in range(0, 360, 45):
        rad = math.radians(angle_deg)
        tx = int(round(cx + math.cos(rad) * 7.5))
        ty = int(round(cy + math.sin(rad) * 7.5))
        pygame.draw.rect(screen, outline, (tx - 3, ty - 3, 6, 6))
    pygame.draw.circle(screen, outline, (cx, cy), 7)

    for angle_deg in range(0, 360, 45):
        rad = math.radians(angle_deg)
        tx = int(round(cx + math.cos(rad) * 7.0))
        ty = int(round(cy + math.sin(rad) * 7.0))
        pygame.draw.rect(screen, color, (tx - 2, ty - 2, 4, 4))
    pygame.draw.circle(screen, color, (cx, cy), 6)
    pygame.draw.circle(screen, outline, (cx, cy), 3)


def draw_settings_badge(screen, rect, hovered=False, label=None, font=None):
    """Draw a medieval wood-and-gold badge button with gear icon (matches HUD & Guild)."""
    bg = (64, 44, 34, 235) if hovered else (38, 26, 20, 222)
    rim = GOLD_COLOR if hovered else (168, 134, 86)

    pygame.draw.rect(screen, (14, 10, 10), rect.inflate(4, 4), border_radius=6)
    surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    pygame.draw.rect(surf, bg, (0, 0, rect.w, rect.h), border_radius=5)
    pygame.draw.line(surf, (96, 70, 50, 160), (4, 3), (rect.w - 5, 3), 2)
    screen.blit(surf, rect.topleft)
    pygame.draw.rect(screen, rim, rect, width=2, border_radius=5)

    gear_col = GOLD_COLOR if hovered else (236, 214, 162)
    if label and font is not None:
        draw_gear_icon(screen, rect.x + 19, rect.centery, color=gear_col)
        txt = font.render(label, True, GOLD_COLOR if hovered else (238, 224, 194))
        screen.blit(txt, (rect.x + 36, rect.centery - txt.get_height() // 2 + 1))
    else:
        draw_gear_icon(screen, rect.centerx, rect.centery, color=gear_col)


class SettingsMenu:
    """Dark-fantasy medieval Settings overlay used on both Start Screen and In-Game."""

    def __init__(self, user_settings, on_fullscreen_toggle=None, on_shake_toggle=None):
        from fonts import get_font

        self.settings = user_settings
        self.on_fullscreen_toggle = on_fullscreen_toggle
        self.on_shake_toggle = on_shake_toggle

        self.is_open = False
        self.context = "start"  # "start" or "ingame"
        self.time = 0.0
        self.selected = 0
        self._selected_btn = 0
        self._hovered_btn = None
        self.dragging_key = None
        self._prev_duck = 1.0

        self.title_font = get_font(26, bold=True)
        self.label_font = get_font(16, bold=True)
        self.val_font = get_font(15, bold=True)
        self.btn_font = get_font(16, bold=True)
        self.hint_font = get_font(12, bold=True)

        self.panel_w = 540
        self.panel_h = 468
        self.panel_rect = pygame.Rect(
            (WIDTH - self.panel_w) // 2,
            (HEIGHT - self.panel_h) // 2,
            self.panel_w,
            self.panel_h,
        )

        self._rows = []
        self._row_rects = []
        self._slider_rects = {}
        self._btn_rects = {}
        self._rebuild_rows()

    def _rebuild_rows(self):
        self._rows = [
            {"key": "master_volume", "label": "Master Volume", "kind": "slider"},
            {"key": "bgm_volume", "label": "Music Volume", "kind": "slider"},
            {"key": "sfx_volume", "label": "SFX Volume", "kind": "slider"},
            {"key": "muted", "label": "Mute All Audio", "kind": "toggle"},
            {"key": "screen_shake", "label": "Screen Shake", "kind": "toggle"},
            {"key": "fullscreen", "label": "Fullscreen", "kind": "toggle"},
        ]

        if self.context == "ingame":
            self._rows.append({"key": "actions", "kind": "actions", "buttons": [
                ("RESUME", "Resume"),
                ("TITLE", "Title Screen"),
                ("QUIT", "Quit"),
            ]})
        else:
            self._rows.append({"key": "actions", "kind": "actions", "buttons": [
                ("RESET", "Reset Defaults"),
                ("CLOSE", "Back"),
            ]})

        self.panel_h = 478 if self.context == "ingame" else 468
        self.panel_rect = pygame.Rect(
            (WIDTH - self.panel_w) // 2,
            (HEIGHT - self.panel_h) // 2,
            self.panel_w,
            self.panel_h,
        )
        self._compute_layout()

    def _compute_layout(self):
        self._row_rects = []
        self._slider_rects = {}
        self._btn_rects = {}

        px, py = self.panel_rect.x, self.panel_rect.y
        row_x = px + 32
        row_w = self.panel_w - 64
        y = py + 94

        for row in self._rows:
            if row["kind"] in ("slider", "toggle"):
                rect = pygame.Rect(row_x, y, row_w, 42)
                self._row_rects.append(rect)
                if row["kind"] == "slider":
                    track_w = 186
                    track_x = rect.right - track_w - 58
                    track_y = rect.centery - 6
                    self._slider_rects[row["key"]] = pygame.Rect(track_x, track_y, track_w, 12)
                y += 46
            else:
                y += 14
                rect = pygame.Rect(row_x, y, row_w, 42)
                self._row_rects.append(rect)
                buttons = row["buttons"]
                gap = 12
                bw = (row_w - gap * (len(buttons) - 1)) // len(buttons)
                for idx, (act_id, _) in enumerate(buttons):
                    bx = row_x + idx * (bw + gap)
                    self._btn_rects[act_id] = pygame.Rect(bx, y, bw, 40)

    def open(self, context="start"):
        self.context = context
        self.is_open = True
        self.selected = 0
        self._selected_btn = 0
        self._hovered_btn = None
        self.dragging_key = None
        self.settings.sync_from_audio(save=False)
        self._rebuild_rows()
        if context == "ingame":
            self._prev_duck = audio._bgm_target_duck
            audio.set_bgm_duck(min(self._prev_duck, 0.45))
        audio.play_click()

    def close(self, play_sound=True):
        if not self.is_open:
            return
        self.is_open = False
        self.dragging_key = None
        if self.context == "ingame":
            audio.set_bgm_duck(self._prev_duck)
        self.settings.save()
        if play_sound:
            audio.play_back()

    def _apply_slider_value(self, key, value, preview=False):
        v = _clamp01(value)
        if key == "master_volume":
            if v == self.settings.master_volume:
                return
            self.settings.master_volume = v
            if v > 0.0 and self.settings.muted:
                self.settings.muted = False
            self.settings.apply_to_audio()
            if preview:
                audio.play_click()
        elif key == "bgm_volume":
            if v == self.settings.bgm_volume:
                return
            self.settings.bgm_volume = v
            self.settings.apply_to_audio()
        elif key == "sfx_volume":
            if v == self.settings.sfx_volume:
                return
            self.settings.sfx_volume = v
            self.settings.apply_to_audio()
            if preview:
                audio.play_confirm()
        self.settings.save()

    def _toggle_key(self, key):
        if key == "muted":
            self.settings.muted = not self.settings.muted
            self.settings.apply_to_audio()
            if not self.settings.muted:
                audio.play_click()
        elif key == "screen_shake":
            self.settings.screen_shake = not self.settings.screen_shake
            if self.on_shake_toggle:
                self.on_shake_toggle(self.settings.screen_shake)
            audio.play_click()
        elif key == "fullscreen":
            self.settings.fullscreen = not self.settings.fullscreen
            audio.play_click()
            if self.on_fullscreen_toggle:
                self.on_fullscreen_toggle(self.settings.fullscreen)
        self.settings.save()

    def _trigger_action(self, act_id):
        if act_id in ("CLOSE", "RESUME"):
            self.close(play_sound=True)
            return "CLOSE"
        if act_id == "RESET":
            prev_fs = self.settings.fullscreen
            self.settings.reset_defaults(save=True)
            self.settings.apply_to_audio()
            if self.on_shake_toggle:
                self.on_shake_toggle(self.settings.screen_shake)
            if prev_fs != self.settings.fullscreen and self.on_fullscreen_toggle:
                self.on_fullscreen_toggle(self.settings.fullscreen)
            audio.play_confirm()
            return "CLICK"
        if act_id == "TITLE":
            self.close(play_sound=False)
            audio.play_confirm()
            return "TITLE"
        if act_id == "QUIT":
            self.settings.save()
            audio.play_back()
            return "QUIT"
        return None

    def _update_slider_from_mouse(self, key, mx, preview=False):
        track = self._slider_rects.get(key)
        if not track:
            return
        ratio = (mx - track.x) / max(1.0, float(track.w))
        snapped = round(max(0.0, min(1.0, ratio)) * 20.0) / 20.0
        self._apply_slider_value(key, snapped, preview=preview)

    def update(self, dt, mouse_pos):
        if not self.is_open:
            return
        self.time += dt

        if self.dragging_key is not None:
            if pygame.mouse.get_pressed()[0]:
                self._update_slider_from_mouse(self.dragging_key, mouse_pos[0], preview=False)
            else:
                if self.dragging_key in ("master_volume", "sfx_volume"):
                    audio.play_click()
                self.dragging_key = None
            return

        # Hover selection tracking
        for idx, rect in enumerate(self._row_rects):
            if rect.collidepoint(mouse_pos):
                if self.selected != idx:
                    self.selected = idx
                    if self._rows[idx]["kind"] != "actions":
                        audio.play_hover()
                break

        new_hov_btn = None
        actions_row = self._rows[-1]
        for b_idx, (act_id, _) in enumerate(actions_row["buttons"]):
            if self._btn_rects[act_id].collidepoint(mouse_pos):
                new_hov_btn = act_id
                self._selected_btn = b_idx
                break
        if new_hov_btn is not None and new_hov_btn != self._hovered_btn:
            audio.play_hover()
        self._hovered_btn = new_hov_btn

    def handle_event(self, event):
        if not self.is_open:
            return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.close(play_sound=True)
                return "CLOSE"

            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % len(self._rows)
                audio.play_hover()
                return None

            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % len(self._rows)
                audio.play_hover()
                return None

            cur = self._rows[self.selected]
            if cur["kind"] == "slider":
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    val = getattr(self.settings, cur["key"])
                    self._apply_slider_value(cur["key"], val - 0.05, preview=True)
                    return "CLICK"
                if event.key in (pygame.K_RIGHT, pygame.K_d):
                    val = getattr(self.settings, cur["key"])
                    self._apply_slider_value(cur["key"], val + 0.05, preview=True)
                    return "CLICK"
            elif cur["kind"] == "toggle":
                if event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d, pygame.K_SPACE, pygame.K_RETURN):
                    self._toggle_key(cur["key"])
                    return "CLICK"
            elif cur["kind"] == "actions":
                buttons = cur["buttons"]
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    self._selected_btn = (self._selected_btn - 1) % len(buttons)
                    audio.play_hover()
                    return None
                if event.key in (pygame.K_RIGHT, pygame.K_d):
                    self._selected_btn = (self._selected_btn + 1) % len(buttons)
                    audio.play_hover()
                    return None
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    act_id = buttons[self._selected_btn % len(buttons)][0]
                    return self._trigger_action(act_id)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            # Clicking outside panel closes Settings
            if not self.panel_rect.collidepoint(pos):
                self.close(play_sound=True)
                return "CLOSE"

            for idx, (row, rect) in enumerate(zip(self._rows, self._row_rects)):
                if row["kind"] == "slider":
                    track = self._slider_rects[row["key"]]
                    hit = track.inflate(16, 22)
                    if hit.collidepoint(pos):
                        self.selected = idx
                        self.dragging_key = row["key"]
                        self._update_slider_from_mouse(row["key"], pos[0], preview=True)
                        return "CLICK"
                elif row["kind"] == "toggle":
                    if rect.collidepoint(pos):
                        self.selected = idx
                        self._toggle_key(row["key"])
                        return "CLICK"
                elif row["kind"] == "actions":
                    for act_id, _ in row["buttons"]:
                        if self._btn_rects[act_id].collidepoint(pos):
                            return self._trigger_action(act_id)

            audio.play_click()
            return "CLICK"

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging_key is not None:
                if self.dragging_key in ("master_volume", "sfx_volume"):
                    audio.play_click()
                self.dragging_key = None

        return None

    def _draw_diamond(self, screen, cx, cy, r, fill, border):
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(screen, fill, pts)
        pygame.draw.polygon(screen, border, pts, 2)

    def draw(self, screen, mouse_pos):
        if not self.is_open:
            return

        # Dimmed atmospheric backdrop
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((10, 8, 12, 186))
        screen.blit(dim, (0, 0))

        box = self.panel_rect
        # Outer dark frame + warm obsidian panel
        pygame.draw.rect(screen, (6, 4, 8), box.inflate(8, 8), border_radius=8)
        panel = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (22, 16, 18, 244), (0, 0, box.w, box.h), border_radius=6)
        pygame.draw.line(panel, (92, 70, 52, 160), (6, 4), (box.w - 7, 4), 2)
        screen.blit(panel, box.topleft)
        pygame.draw.rect(screen, (186, 150, 92), box, width=2, border_radius=6)
        pygame.draw.rect(screen, (78, 60, 48), box.inflate(-8, -8), width=1, border_radius=4)

        # Corner gold rivets
        for rx, ry in (
            (box.left + 10, box.top + 10),
            (box.right - 10, box.top + 10),
            (box.left + 10, box.bottom - 10),
            (box.right - 10, box.bottom - 10),
        ):
            pygame.draw.circle(screen, (238, 206, 128), (rx, ry), 3)
            pygame.draw.circle(screen, (42, 26, 18), (rx, ry), 3, 1)

        # Header title & ornamental rule
        header_txt = "PAUSED  -  SETTINGS" if self.context == "ingame" else "SETTINGS"
        title_shad = self.title_font.render(header_txt, True, (8, 6, 10))
        title_surf = self.title_font.render(header_txt, True, (246, 228, 186))
        tx = box.centerx - title_surf.get_width() // 2
        ty = box.top + 24
        screen.blit(title_shad, (tx + 2, ty + 2))
        screen.blit(title_surf, (tx, ty))

        div_y = box.top + 68
        pygame.draw.line(screen, (132, 102, 66), (box.left + 44, div_y), (box.centerx - 16, div_y), 2)
        pygame.draw.line(screen, (132, 102, 66), (box.centerx + 16, div_y), (box.right - 44, div_y), 2)
        self._draw_diamond(screen, box.centerx, div_y, 5, (148, 44, 34), (226, 186, 114))

        # Setting rows
        for idx, (row, rect) in enumerate(zip(self._rows, self._row_rects)):
            is_sel = (idx == self.selected)
            if row["kind"] in ("slider", "toggle"):
                if is_sel:
                    pulse = 58 + int(math.sin(self.time * 4.5) * 12)
                    hi = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
                    pygame.draw.rect(hi, (138, 104, 68, pulse), (0, 0, rect.w, rect.h), border_radius=4)
                    screen.blit(hi, rect.topleft)
                    pygame.draw.rect(screen, (186, 150, 92), rect, width=1, border_radius=4)

                lbl_col = (250, 240, 218) if is_sel else (206, 196, 182)
                lbl = self.label_font.render(row["label"], True, lbl_col)
                screen.blit(lbl, (rect.x + 14, rect.centery - lbl.get_height() // 2 + 1))

                if row["kind"] == "slider":
                    key = row["key"]
                    val = getattr(self.settings, key)
                    track = self._slider_rects[key]
                    is_dim = self.settings.muted

                    pygame.draw.rect(screen, (12, 9, 12), track.inflate(4, 4), border_radius=5)
                    pygame.draw.rect(screen, (48, 38, 36), track, border_radius=4)

                    fill_w = int(track.w * val)
                    if fill_w > 0:
                        fill_col = (122, 110, 96) if is_dim else (218, 168, 72)
                        hi_col = (158, 146, 132) if is_dim else (252, 224, 142)
                        pygame.draw.rect(screen, fill_col, (track.x, track.y, fill_w, track.h), border_radius=4)
                        pygame.draw.rect(screen, hi_col, (track.x + 2, track.y + 2, max(0, fill_w - 4), 3), border_radius=2)
                    pygame.draw.rect(screen, (152, 122, 78), track, width=1, border_radius=4)

                    # Carved thumb knob
                    kx = track.x + fill_w
                    knob = pygame.Rect(kx - 7, track.centery - 10, 14, 20)
                    pygame.draw.rect(screen, (14, 10, 12), knob.inflate(4, 4), border_radius=4)
                    pygame.draw.rect(screen, (242, 212, 134) if (is_sel or self.dragging_key == key) else (196, 162, 96), knob, border_radius=3)
                    pygame.draw.rect(screen, (64, 42, 24), knob, width=2, border_radius=3)

                    pct = self.val_font.render(f"{int(round(val * 100))}%", True, (146, 138, 130) if is_dim else GOLD_COLOR)
                    screen.blit(pct, (rect.right - pct.get_width() - 10, rect.centery - pct.get_height() // 2 + 1))

                elif row["kind"] == "toggle":
                    key = row["key"]
                    active = getattr(self.settings, key)
                    pill = pygame.Rect(rect.right - 96, rect.centery - 14, 84, 28)

                    if key == "muted":
                        bg = (142, 46, 42) if active else (46, 52, 48)
                        border = (232, 108, 96) if active else (138, 126, 108)
                        t_txt = "MUTED" if active else "OFF"
                        t_col = (255, 232, 224) if active else (210, 204, 194)
                    else:
                        bg = (54, 114, 62) if active else (68, 46, 44)
                        border = PASS_COLOR if active else (152, 116, 102)
                        t_txt = "ON" if active else "OFF"
                        t_col = (242, 255, 236) if active else (218, 196, 186)

                    pygame.draw.rect(screen, (10, 8, 10), pill.inflate(4, 4), border_radius=5)
                    pygame.draw.rect(screen, bg, pill, border_radius=4)
                    pygame.draw.rect(screen, border, pill, width=2, border_radius=4)
                    ts = self.val_font.render(t_txt, True, t_col)
                    screen.blit(ts, (pill.centerx - ts.get_width() // 2, pill.centery - ts.get_height() // 2 + 1))

            else:
                for b_idx, (act_id, label) in enumerate(row["buttons"]):
                    brect = self._btn_rects[act_id]
                    hov = brect.collidepoint(mouse_pos) or (is_sel and b_idx == self._selected_btn)
                    if act_id in ("RESUME", "CLOSE"):
                        bg = (74, 106, 62) if hov else (50, 74, 44)
                        border = GOLD_COLOR if hov else (142, 178, 118)
                    elif act_id == "QUIT":
                        bg = (128, 46, 42) if hov else (86, 34, 34)
                        border = GOLD_COLOR if hov else (178, 92, 84)
                    else:
                        bg = (76, 54, 38) if hov else (48, 34, 26)
                        border = GOLD_COLOR if hov else (158, 126, 82)

                    pygame.draw.rect(screen, (10, 8, 10), brect.inflate(4, 4), border_radius=5)
                    pygame.draw.rect(screen, bg, brect, border_radius=4)
                    pygame.draw.rect(screen, border, brect, width=2, border_radius=4)
                    bs = self.btn_font.render(label, True, (255, 246, 224) if hov else (232, 222, 206))
                    screen.blit(bs, (brect.centerx - bs.get_width() // 2, brect.centery - bs.get_height() // 2 + 1))

        # Subtle footer hint
        hint = self.hint_font.render("[ ESC ] Back   |   [ Drag / Arrows ] Adjust   |   [ M ] Mute", True, (152, 138, 120))
        screen.blit(hint, (box.centerx - hint.get_width() // 2, box.bottom - 26))
