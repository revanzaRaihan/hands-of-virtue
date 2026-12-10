import os
import math
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR, GOLD_COLOR, TEXT_COLOR
from fonts import get_font
from audio import audio


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _sample_gradient(stops, t):
    t = max(0.0, min(1.0, t))
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            local = (t - t0) / max(0.0001, t1 - t0)
            return _lerp_color(c0, c1, local)
    return stops[-1][1]


class DayEndTransition:
    """Battle -> Guild bridge: Royal Guild scroll unrolling and rolling left-to-right."""

    def __init__(self):
        self.state = "IDLE"  # IDLE, UNROLL, HOLD, ROLL_OUT
        self.timer = 0.0
        self.time = 0.0
        self.midpoint_fired = False
        self.day_number = 1

        self.unroll_dur = 0.88
        self.hold_dur = 1.05
        self.roll_out_dur = 0.78

        self.scroll_left = pygame.image.load(
            os.path.join(ASSETS_DIR, "ui_trans_scroll_left.png")
        ).convert_alpha()
        self.scroll_mid = pygame.image.load(
            os.path.join(ASSETS_DIR, "ui_trans_scroll_mid.png")
        ).convert_alpha()
        self.scroll_right = pygame.image.load(
            os.path.join(ASSETS_DIR, "ui_trans_scroll_right.png")
        ).convert_alpha()

        self.lw = self.scroll_left.get_width()
        self.rw = self.scroll_right.get_width()
        self.cuff_w = 36  # 9px * 4 built-in parchment cuff on each spindle sprite
        self.sh = self.scroll_left.get_height()
        self.max_inner_w = 736  # Exact multiple of 64px tile width
        self.total_w = self.lw + self.max_inner_w + self.rw
        self.base_x = (WIDTH - self.total_w) // 2
        self.base_y = (HEIGHT - self.sh) // 2

        self.title_font = get_font(54, bold=True)
        self.sub_font = get_font(21, bold=True)

        self.bg_color = (14, 10, 12)
        self.glow_surf = self._build_warm_glow(520, 220)
        self.wipe_in_grad = self._build_horizontal_gradient(220, left_opaque=True)
        self.wipe_out_grad = self._build_horizontal_gradient(220, left_opaque=False)

        self.parchment_full = pygame.Surface((self.max_inner_w, self.sh), pygame.SRCALPHA)
        self._compose_parchment(1)

    def _build_warm_glow(self, rx, ry):
        gw, gh = 160, 80
        surf = pygame.Surface((gw, gh), pygame.SRCALPHA)
        cx, cy = gw * 0.5, gh * 0.5
        for y in range(gh):
            for x in range(gw):
                d = math.hypot((x - cx) / cx, (y - cy) / cy)
                if d < 1.0:
                    f = (1.0 - d) ** 2.2
                    surf.set_at((x, y), (244, 174, 82, int(64 * f)))
        return pygame.transform.smoothscale(surf, (rx * 2, ry * 2))

    def _build_horizontal_gradient(self, w, left_opaque=True):
        band = pygame.Surface((w, 1), pygame.SRCALPHA)
        r, g, b = self.bg_color
        for x in range(w):
            t = x / max(1.0, float(w - 1))
            f = 1.0 - t if left_opaque else t
            f = f * f * (3.0 - 2.0 * f)
            band.set_at((x, 0), (r, g, b, int(255 * f)))
        return pygame.transform.scale(band, (w, HEIGHT))

    def _draw_diamond(self, surf, cx, cy, r, fill, border):
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, border, pts, 2)

    def _compose_parchment(self, day_number):
        self.parchment_full.fill((0, 0, 0, 0))
        mw = self.scroll_mid.get_width()
        for x in range(0, self.max_inner_w, mw):
            self.parchment_full.blit(self.scroll_mid, (x, 0))

        cx = self.max_inner_w // 2
        cy = 148  # Exact vertical center of the parchment sheet (y=40..256)

        ink_dark = (42, 22, 16)
        ink_crimson = (122, 38, 28)
        ink_rule = (156, 112, 68)
        emboss = (252, 236, 204)
        gold_fill = (228, 176, 84)

        # Corner filigree brackets inside the crimson border
        pad_x, top_y, bot_y = 22, 74, 222
        arm = 18
        for bx, dx in ((pad_x, 1), (self.max_inner_w - pad_x, -1)):
            for by, dy in ((top_y, 1), (bot_y, -1)):
                pygame.draw.line(self.parchment_full, ink_rule, (bx, by), (bx + dx * arm, by), 2)
                pygame.draw.line(self.parchment_full, ink_rule, (bx, by), (bx, by + dy * arm), 2)
                pygame.draw.rect(self.parchment_full, ink_crimson, (bx - 2, by - 2, 5, 5))

        # Subtle top header flourish
        top_fy = cy - 56
        pygame.draw.line(self.parchment_full, ink_rule, (cx - 92, top_fy), (cx - 14, top_fy), 2)
        pygame.draw.line(self.parchment_full, ink_rule, (cx + 14, top_fy), (cx + 92, top_fy), 2)
        self._draw_diamond(self.parchment_full, cx, top_fy, 5, gold_fill, ink_dark)

        # Main centerpiece title: GUILD
        title_txt = "GUILD"
        title_hi = self.title_font.render(title_txt, True, emboss)
        title_fg = self.title_font.render(title_txt, True, ink_dark)
        tx = cx - title_fg.get_width() // 2
        ty = cy - 18 - title_fg.get_height() // 2
        self.parchment_full.blit(title_hi, (tx + 2, ty + 2))
        self.parchment_full.blit(title_fg, (tx, ty))

        # Middle ornamental divider rule
        div_y = cy + 20
        pygame.draw.line(self.parchment_full, ink_rule, (cx - 170, div_y), (cx - 16, div_y), 2)
        pygame.draw.line(self.parchment_full, ink_rule, (cx + 16, div_y), (cx + 170, div_y), 2)
        self._draw_diamond(self.parchment_full, cx, div_y, 6, ink_crimson, ink_dark)

        # Subtitle below GUILD: DAY X COMPLETED
        sub_txt = f"DAY {day_number} COMPLETED"
        sub_hi = self.sub_font.render(sub_txt, True, emboss)
        sub_fg = self.sub_font.render(sub_txt, True, ink_crimson)
        sx = cx - sub_fg.get_width() // 2
        sy = cy + 46 - sub_fg.get_height() // 2
        self.parchment_full.blit(sub_hi, (sx + 1, sy + 2))
        self.parchment_full.blit(sub_fg, (sx, sy))

    def start(self, day_number=1):
        self.day_number = int(day_number)
        self._compose_parchment(self.day_number)
        self.state = "UNROLL"
        self.timer = 0.0
        self.time = 0.0
        self.midpoint_fired = False
        audio.stop_bgm(fade_sec=0.45)
        audio.play("scroll_open")

    def is_active(self):
        return self.state != "IDLE"

    def is_blocking_input(self):
        return self.state != "IDLE"

    def update(self, dt):
        if self.state == "IDLE":
            return None

        self.timer += dt
        self.time += dt

        if self.state == "UNROLL":
            if self.timer >= self.unroll_dur:
                self.state = "HOLD"
                self.timer = 0.0
                if not self.midpoint_fired:
                    self.midpoint_fired = True
                    return "MIDPOINT"

        elif self.state == "HOLD":
            if self.timer >= self.hold_dur:
                self.state = "ROLL_OUT"
                self.timer = 0.0
                audio.play("scroll_close")

        elif self.state == "ROLL_OUT":
            if self.timer >= self.roll_out_dur:
                self.state = "IDLE"
                self.timer = 0.0

        return None

    def _draw_backdrop_wipe_in(self, screen, t):
        # Sweep dark obsidian curtain left-to-right, guaranteed 100% opaque by t=1.0
        eased = 1.0 - (1.0 - t) ** 2.4
        gw = self.wipe_in_grad.get_width()
        solid_end = int((WIDTH + gw) * eased) - gw

        if solid_end >= WIDTH:
            screen.fill(self.bg_color)
            return

        if solid_end > 0:
            pygame.draw.rect(screen, self.bg_color, (0, 0, solid_end, HEIGHT))
        screen.blit(self.wipe_in_grad, (solid_end, 0))

        # Subtle overall dim on the uncovered right side so battleground settles smoothly
        rem_x = max(0, solid_end)
        if rem_x < WIDTH:
            dim_a = int(t * 175)
            if dim_a > 0:
                dim = pygame.Surface((WIDTH - rem_x, HEIGHT), pygame.SRCALPHA)
                dim.fill((14, 10, 12, dim_a))
                screen.blit(dim, (rem_x, 0))

    def _draw_backdrop_wipe_out(self, screen, t):
        # Clear dark curtain left-to-right to unveil the Guild underneath
        eased = t * t * (3.0 - 2.0 * t)
        gw = self.wipe_out_grad.get_width()
        clear_end = int((WIDTH + gw) * eased) - gw

        if clear_end < WIDTH:
            grad_x = clear_end
            solid_x = max(0, grad_x + gw)
            if grad_x < WIDTH and grad_x + gw > 0:
                screen.blit(self.wipe_out_grad, (grad_x, 0))
            if solid_x < WIDTH:
                pygame.draw.rect(screen, self.bg_color, (solid_x, 0, WIDTH - solid_x, HEIGHT))

    def draw(self, screen):
        if self.state == "IDLE":
            return

        if self.state == "UNROLL":
            t = min(1.0, self.timer / self.unroll_dur)
            self._draw_backdrop_wipe_in(screen, t)

            slide_in = 1.0 - (1.0 - min(1.0, t / 0.28)) ** 3
            left_x = int(self.base_x - 68 * (1.0 - slide_in))

            unroll_eased = 1.0 - (1.0 - t) ** 3
            full_span = self.max_inner_w + self.cuff_w * 2
            cur_span = int(full_span * unroll_eased)
            visible_w = max(0, min(self.max_inner_w, cur_span - self.cuff_w * 2))
            cuff_overlap = max(0, self.cuff_w * 2 - cur_span)

            glow_a = int(unroll_eased * 220)
            self.glow_surf.set_alpha(glow_a)
            screen.blit(
                self.glow_surf,
                (WIDTH // 2 - self.glow_surf.get_width() // 2, HEIGHT // 2 - self.glow_surf.get_height() // 2),
            )

            sy = self.base_y
            px = left_x + self.lw
            if visible_w > 0:
                sub = self.parchment_full.subsurface((0, 0, visible_w, self.sh))
                screen.blit(sub, (px, sy))

            right_x = px + visible_w - cuff_overlap
            if cuff_overlap > 0:
                # Clip left spindle's protruding parchment cuff so spindles meet wood-to-wood when shut
                keep_lw = max(1, self.lw - (cuff_overlap // 2))
                keep_rw = max(1, self.rw - (cuff_overlap - cuff_overlap // 2))
                screen.blit(self.scroll_left.subsurface((0, 0, keep_lw, self.sh)), (left_x, sy))
                r_off = self.rw - keep_rw
                screen.blit(self.scroll_right.subsurface((r_off, 0, keep_rw, self.sh)), (right_x + r_off, sy))
            else:
                screen.blit(self.scroll_left, (left_x, sy))
                screen.blit(self.scroll_right, (right_x, sy))

        elif self.state == "HOLD":
            screen.fill(self.bg_color)
            pulse = 210 + int(math.sin(self.time * 4.0) * 35)
            self.glow_surf.set_alpha(pulse)
            screen.blit(
                self.glow_surf,
                (WIDTH // 2 - self.glow_surf.get_width() // 2, HEIGHT // 2 - self.glow_surf.get_height() // 2),
            )

            bob = int(round(math.sin(self.timer * 3.0) * 2.0))
            sy = self.base_y + bob
            px = self.base_x + self.lw
            screen.blit(self.parchment_full, (px, sy))
            screen.blit(self.scroll_left, (self.base_x, sy))
            screen.blit(self.scroll_right, (px + self.max_inner_w, sy))

        elif self.state == "ROLL_OUT":
            t = min(1.0, self.timer / self.roll_out_dur)
            self._draw_backdrop_wipe_out(screen, t)

            roll_phase = min(1.0, t / 0.82)
            roll_eased = roll_phase * roll_phase * (3.0 - 2.0 * roll_phase)
            full_span = self.max_inner_w + self.cuff_w * 2
            rolled_total = int(full_span * roll_eased)
            rolled_px = min(self.max_inner_w, rolled_total)
            rem_w = self.max_inner_w - rolled_px
            cuff_overlap = max(0, rolled_total - self.max_inner_w)

            drift_x = 0
            alpha = 255
            if t > 0.82:
                out_t = (t - 0.82) / 0.18
                drift_x = int((out_t ** 2) * 96)
                alpha = int(255 * (1.0 - out_t))

            sy = self.base_y
            left_x = self.base_x + rolled_px + cuff_overlap + drift_x
            right_x = self.base_x + self.lw + self.max_inner_w + drift_x

            if rem_w > 0:
                sub = self.parchment_full.subsurface((rolled_px, 0, rem_w, self.sh))
                screen.blit(sub, (self.base_x + self.lw + rolled_px, sy))

            keep_lw = max(1, self.lw - (cuff_overlap // 2))
            keep_rw = max(1, self.rw - (cuff_overlap - cuff_overlap // 2))
            r_off = self.rw - keep_rw
            sl_part = self.scroll_left.subsurface((0, 0, keep_lw, self.sh))
            sr_part = self.scroll_right.subsurface((r_off, 0, keep_rw, self.sh))

            if alpha >= 255:
                screen.blit(sl_part, (left_x, sy))
                screen.blit(sr_part, (right_x + r_off, sy))
            elif alpha > 2:
                sl = sl_part.copy()
                sr = sr_part.copy()
                sl.set_alpha(alpha)
                sr.set_alpha(alpha)
                screen.blit(sl, (left_x, sy))
                screen.blit(sr, (right_x + r_off, sy))


class DawnTransition:
    """Guild -> Battle bridge: Slow pixel-art Night turning into Day."""

    def __init__(self):
        self.state = "IDLE"  # IDLE, FADE_IN, DAWN_PLAY, FADE_OUT
        self.timer = 0.0
        self.day_number = 2
        self.midpoint_fired = False

        self.fade_in_dur = 0.70
        self.dawn_dur = 2.60
        self.fade_out_dur = 0.85

        self.moon = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_moon.png")).convert_alpha()
        self.sun = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_sun.png")).convert_alpha()
        self.stars = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_stars.png")).convert_alpha()
        self.clouds = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_clouds.png")).convert_alpha()
        self.hills_back = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_hills_back.png")).convert_alpha()
        self.hills_front = pygame.image.load(os.path.join(ASSETS_DIR, "dawn_hills_front.png")).convert_alpha()

        self.canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.day_font = get_font(52, bold=True)
        self.sub_font = get_font(16, bold=True)

        self.sky_top_stops = [
            (0.00, (12, 14, 34)),
            (0.35, (28, 24, 62)),
            (0.65, (86, 68, 118)),
            (1.00, (92, 162, 224)),
        ]
        self.sky_bot_stops = [
            (0.00, (24, 28, 58)),
            (0.35, (92, 54, 88)),
            (0.65, (238, 134, 76)),
            (1.00, (248, 218, 152)),
        ]

    def start(self, next_day_number):
        self.day_number = next_day_number
        self.state = "FADE_IN"
        self.timer = 0.0
        self.midpoint_fired = False
        audio.stop_bgm(fade_sec=0.50)

    def is_active(self):
        return self.state != "IDLE"

    def is_blocking_input(self):
        return self.state != "IDLE"

    def update(self, dt):
        """Returns 'MIDPOINT' once when fully covered (ready to swap Guild -> Battle)."""
        if self.state == "IDLE":
            return None

        self.timer += dt

        if self.state == "FADE_IN":
            if self.timer >= self.fade_in_dur:
                self.state = "DAWN_PLAY"
                self.timer = 0.0
                audio.play("dawn_chime")
                if not self.midpoint_fired:
                    self.midpoint_fired = True
                    return "MIDPOINT"

        elif self.state == "DAWN_PLAY":
            if self.timer >= self.dawn_dur:
                self.state = "FADE_OUT"
                self.timer = 0.0

        elif self.state == "FADE_OUT":
            if self.timer >= self.fade_out_dur:
                self.state = "IDLE"
                self.timer = 0.0

        return None

    def _render_dawn_scene(self, progress):
        # Smooth S-curve for natural dawn pacing
        p = progress * progress * (3.0 - 2.0 * progress)

        top_col = _sample_gradient(self.sky_top_stops, p)
        bot_col = _sample_gradient(self.sky_bot_stops, p)

        # Stepped pixel-art sky bands
        bands = 18
        band_h = HEIGHT // bands + 1
        for i in range(bands):
            col = _lerp_color(top_col, bot_col, i / (bands - 1))
            pygame.draw.rect(self.canvas, col, (0, i * band_h, WIDTH, band_h))

        # Twinkling stars fading out as night ends
        star_alpha = int(max(0.0, 1.0 - p * 1.85) * 255)
        if star_alpha > 4:
            self.stars.set_alpha(star_alpha)
            self.canvas.blit(self.stars, (0, 0))

        # Moon arcing down to the left horizon
        moon_x = int(WIDTH * 0.34 - p * 210)
        moon_y = int(130 + (p ** 1.4) * 430)
        moon_alpha = int(max(0.0, 1.0 - p * 1.45) * 255)
        if moon_alpha > 4:
            self.moon.set_alpha(moon_alpha)
            self.canvas.blit(self.moon, (moon_x - self.moon.get_width() // 2, moon_y - self.moon.get_height() // 2))

        # Sun rising smoothly from behind the hills
        sun_p = max(0.0, (p - 0.15) / 0.85)
        sun_eased = 1.0 - (1.0 - sun_p) ** 2.2
        sun_x = int(WIDTH * 0.62 - sun_eased * 150)
        sun_y = int(590 - sun_eased * 370)
        if sun_p > 0.0:
            self.canvas.blit(self.sun, (sun_x - self.sun.get_width() // 2, sun_y - self.sun.get_height() // 2))

        # Drifting pixel clouds
        cloud_x = int(-40 + progress * 90)
        cloud_alpha = int(95 + p * 125)
        self.clouds.set_alpha(cloud_alpha)
        self.canvas.blit(self.clouds, (cloud_x, 96))

        # Distant hills & foreground pine forest silhouette
        self.canvas.blit(self.hills_back, (0, 0))
        self.canvas.blit(self.hills_front, (0, 0))

        # Day title gently fades in as morning breaks
        if progress > 0.32:
            txt_t = min(1.0, (progress - 0.32) / 0.28)
            alpha = int(txt_t * 255)
            title = self.day_font.render(f"DAY {self.day_number}", True, (255, 246, 220))
            shadow = self.day_font.render(f"DAY {self.day_number}", True, (20, 16, 24))
            sub = self.sub_font.render("A NEW MORNING BEGINS", True, (244, 214, 152))

            title.set_alpha(alpha)
            shadow.set_alpha(alpha)
            sub.set_alpha(alpha)

            tx = WIDTH // 2 - title.get_width() // 2
            ty = HEIGHT // 2 - 48
            self.canvas.blit(shadow, (tx + 4, ty + 4))
            self.canvas.blit(title, (tx, ty))
            self.canvas.blit(sub, (WIDTH // 2 - sub.get_width() // 2, ty + 62))

    def draw(self, screen):
        if self.state == "IDLE":
            return

        if self.state == "FADE_IN":
            t = min(1.0, self.timer / self.fade_in_dur)
            eased = t * t * (3.0 - 2.0 * t)
            self._render_dawn_scene(0.0)
            self.canvas.set_alpha(int(eased * 255))
            screen.blit(self.canvas, (0, 0))

        elif self.state == "DAWN_PLAY":
            t = min(1.0, self.timer / self.dawn_dur)
            self._render_dawn_scene(t)
            self.canvas.set_alpha(255)
            screen.blit(self.canvas, (0, 0))

        elif self.state == "FADE_OUT":
            t = min(1.0, self.timer / self.fade_out_dur)
            eased = t * t * (3.0 - 2.0 * t)
            self._render_dawn_scene(1.0)
            self.canvas.set_alpha(int((1.0 - eased) * 255))
            screen.blit(self.canvas, (0, 0))