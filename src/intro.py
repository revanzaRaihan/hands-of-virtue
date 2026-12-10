import os
import math
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR, TEXT_COLOR, GOLD_COLOR, BASE_BILL
from fonts import get_font
from audio import audio


BILL_STORIES = [
    (
        "THE BROKEN FOUNTAIN",
        "Know all men by these presents that you slept through guild orientation "
        "and punched the Mayor's lucky marble statue, mistaking it for a giant slime. "
        "Work off the first repair tab before dusk falls."
    ),
    (
        "TAVERN CHAIR INCIDENT",
        "Be it known that you attempted to arm-wrestle a barrel of dwarven ale last "
        "night and snapped two oak stools in half. The carpenter has doubled his "
        "rates exclusively for your ledger."
    ),
    (
        "THE STRAY CAT TAX",
        "Whereas you fed three alley cats the guild's smoked salmon ration, twelve "
        "of them now sleep upon the counter. Their daily milk bowls are hereby "
        "charged to your account."
    ),
    (
        "RELIC INSURANCE",
        "The town council heard you were 'warming up' near the old ruins. They "
        "slapped a preventative statue-insurance fee on your name before you even "
        "left bed this morning."
    ),
    (
        "NOISE COMPLAINT",
        "Your punches echoed all the way to the baker's cellar and collapsed his "
        "sourdough rack. He demands compensation in gold coin—and firmly refuses "
        "to accept slime jelly."
    ),
    (
        "THE MISSING BELL",
        "Someone rang the morning tower bell so hard it sailed into the duck pond. "
        "Nobody saw the culprit, yet every soul in the tavern immediately pointed "
        "at your gauntlets."
    ),
    (
        "GUILD ROOF REPAIR",
        "A slime you uppercutted yesterday came back down through the tavern "
        "chimney and ruined the evening stew. Today's tab covers shingles, soup, "
        "and my headache."
    ),
    (
        "ROYAL AUDITOR'S VISIT",
        "A royal inspector beheld your punch crater and declared it an unlicensed "
        "quarry. Settle the permit fee before they confiscate your favorite "
        "punching gloves."
    ),
]


class RoundIntro:
    def __init__(self):
        self.steps = ["3", "2", "1", "SMASH IT ALL!"]
        self.step_duration = 0.65
        self.total_duration = self.step_duration * len(self.steps)

        self.parchment = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_parchment.png")).convert_alpha()
        self.hand_l = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_hand_l.png")).convert_alpha()
        self.hand_r = pygame.image.load(os.path.join(ASSETS_DIR, "ui_letter_hand_r.png")).convert_alpha()

        self.big_font = get_font(54, bold=True)
        self.header_font = get_font(26, bold=True)
        self.sub_font = get_font(15, bold=True)
        self.body_font = get_font(15, bold=False)
        self.sign_font = get_font(20, bold=True)
        self.small_font = get_font(12, bold=True)

        self.reset(1, BASE_BILL)

    def reset(self, round_number=1, bill=BASE_BILL, can_skip=False):
        self.round_number = round_number
        self.bill = bill
        self.can_skip = bool(can_skip)
        self.skip_btn_rect = None
        self.skip_hovered = False
        self._prev_skip_hovered = False
        self.phase = "NOTE"  # NOTE -> NOTE_EXIT -> COUNTDOWN
        self.slide_t = 0.0
        self.hands_t = 0.0
        self.exit_t = 0.0
        self.note_time = 0.0
        self.timer = 0.0
        self.active = True
        self._slide_sfx_played = False
        self._grip_sfx_played = False
        self._last_countdown_idx = -1

        if round_number <= len(BILL_STORIES):
            self.note_heading, self.note_body = BILL_STORIES[round_number - 1]
        else:
            self.note_heading = f"ESCALATING TAB #{round_number}"
            self.note_body = (
                "The Guildmaster stopped listing individual damages and simply "
                "multiplied yesterday's bill by your reputation. Good luck out there."
            )

    def handle_event(self, event):
        if not self.active or self.phase != "NOTE":
            return None
        if self.hands_t < 0.75:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                audio.play_click()
            return None
        if self.can_skip:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                return "SKIP"
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and self.skip_btn_rect is not None
                and self.skip_btn_rect.collidepoint(event.pos)
            ):
                return "SKIP"
        if (event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN)) or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
        ):
            self.phase = "NOTE_EXIT"
            self.exit_t = 0.0
            audio.play("paper_dismiss")
            return "START"
        return None

    def update(self, dt, mouse_pos=None):
        if not self.active:
            return True

        if self.phase == "NOTE":
            self.note_time += dt
            if not self._slide_sfx_played:
                self._slide_sfx_played = True
                audio.play("paper_slide")
            if self.slide_t < 1.0:
                self.slide_t = min(1.0, self.slide_t + dt * 1.85)
            else:
                if not self._grip_sfx_played:
                    self._grip_sfx_played = True
                    audio.play("paper_grip")
                self.hands_t = min(1.0, self.hands_t + dt * 2.8)
            if (
                self.can_skip
                and self.hands_t >= 0.75
                and mouse_pos is not None
                and self.skip_btn_rect is not None
            ):
                self.skip_hovered = self.skip_btn_rect.collidepoint(mouse_pos)
                if self.skip_hovered and not self._prev_skip_hovered:
                    audio.play_hover()
                self._prev_skip_hovered = self.skip_hovered
            else:
                self.skip_hovered = False
                self._prev_skip_hovered = False
            return False

        if self.phase == "NOTE_EXIT":
            self.exit_t = min(1.0, self.exit_t + dt * 3.4)
            if self.exit_t >= 1.0:
                self.phase = "COUNTDOWN"
                self.timer = 0.0
                self._last_countdown_idx = -1
            return False

        self.timer += dt
        idx = min(len(self.steps) - 1, int(self.timer / self.step_duration))
        if idx != self._last_countdown_idx:
            self._last_countdown_idx = idx
            audio.play_countdown(idx)
            if idx == len(self.steps) - 1:
                audio.play_bgm("battle", fade_sec=0.35)

        if self.timer >= self.total_duration:
            self.timer = self.total_duration
            self.active = False
            return True
        return False

    def get_zoom(self):
        if not self.active:
            return 1.0
        if self.phase in ("NOTE", "NOTE_EXIT"):
            return 1.85
        t = min(1.0, self.timer / self.total_duration)
        eased = 1.0 - (1.0 - t) ** 3
        return 1.85 - (0.85 * eased)

    def get_hud_progress(self):
        if not self.active:
            return 1.0
        if self.phase in ("NOTE", "NOTE_EXIT"):
            return 0.0
        start = self.total_duration * 0.45
        if self.timer <= start:
            return 0.0
        return min(1.0, (self.timer - start) / (self.total_duration - start))

    def _wrap_text(self, font, text, max_w):
        words = text.split(" ")
        lines = []
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            if font.size(test)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def _draw_bill_note(self, screen):
        if self.phase == "NOTE":
            # Smooth ease-out-back settle from top of screen
            s = self.slide_t
            slide_eased = 1.0 - (1.0 - s) ** 3
            hands_eased = 1.0 - (1.0 - self.hands_t) ** 3
            dim_ratio = slide_eased
        else:
            e = self.exit_t
            slide_eased = 1.0 - (e ** 2) * 1.4
            hands_eased = max(0.0, 1.0 - e * 1.5)
            dim_ratio = max(0.0, 1.0 - e)

        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((12, 10, 12, int(165 * max(0.0, min(1.0, dim_ratio)))))
        screen.blit(dim, (0, 0))

        pw, ph = self.parchment.get_size()
        target_y = (HEIGHT - ph) // 2
        start_y = -ph - 40

        # Gentle breathing sway once held by both hands
        sway_y = math.sin(self.note_time * 2.2) * 3.0 * hands_eased if self.phase == "NOTE" else 0.0
        lx = (WIDTH - pw) // 2
        ly = int(start_y + (target_y - start_y) * slide_eased + sway_y)

        # Drop shadow under parchment
        shad = pygame.Surface((pw + 12, ph + 12), pygame.SRCALPHA)
        pygame.draw.rect(shad, (10, 8, 10, 130), (0, 0, pw + 12, ph + 12), border_radius=6)
        screen.blit(shad, (lx + 6, ly + 8))

        # Parchment deed sprite
        screen.blit(self.parchment, (lx, ly))

        # --- Vintage Deed Ink Typography ---
        ink_dark = (42, 26, 18)
        ink_mid = (72, 46, 30)
        ink_soft = (112, 78, 52)

        # Formal title
        day_tag = self.small_font.render(f"GUILD LEDGER  -  DAY {self.round_number}", True, ink_soft)
        screen.blit(day_tag, (lx + 148, ly + 52))

        title = self.header_font.render(self.note_heading, True, ink_dark)
        screen.blit(title, (lx + (pw - title.get_width()) // 2, ly + 86))

        pygame.draw.line(screen, (158, 126, 86), (lx + 56, ly + 124), (lx + pw - 56, ly + 124), 2)

        # Body paragraph
        body_y = ly + 144
        for line in self._wrap_text(self.body_font, self.note_body, pw - 116):
            surf = self.body_font.render(line, True, ink_mid)
            screen.blit(surf, (lx + 58, body_y))
            body_y += 28

        # Bill due callout line
        bill_y = ly + ph - 196
        pygame.draw.line(screen, (158, 126, 86), (lx + 56, bill_y - 12), (lx + pw - 56, bill_y - 12), 1)
        bill_lbl = self.sub_font.render("SUM DUE UPON SUNDOWN:", True, ink_soft)
        bill_val = self.header_font.render(f"{self.bill} GOLD", True, (148, 36, 28))
        screen.blit(bill_lbl, (lx + 58, bill_y + 4))
        screen.blit(bill_val, (lx + pw - 58 - bill_val.get_width(), bill_y - 4))
        pygame.draw.line(screen, (158, 126, 86), (lx + 56, bill_y + 34), (lx + pw - 56, bill_y + 34), 1)

        # Witness / Sealed footer (left) + Lady's signature (right, next to wax seal)
        foot_y = ly + ph - 134
        f1 = self.small_font.render("Sealed and Delivered", True, ink_soft)
        f2 = self.small_font.render("by order of the Guild.", True, ink_soft)
        screen.blit(f1, (lx + 58, foot_y))
        screen.blit(f2, (lx + 58, foot_y + 18))

        sig = self.sign_font.render("- Lady", True, ink_dark)
        screen.blit(sig, (lx + pw - 216, foot_y + 10))

        # --- Both Hands Gripping Each Side of the Letter ---
        if hands_eased > 0.01:
            hw, hh = self.hand_l.get_size()
            grip_y = ly + int(ph * 0.44)

            # Slide in from outer left & right edges to grip the parchment
            slide_out = int((1.0 - hands_eased) * 190)
            left_x = lx - 74 - slide_out
            right_x = lx + pw - hw + 74 + slide_out

            screen.blit(self.hand_l, (left_x, grip_y))
            screen.blit(self.hand_r, (right_x, grip_y))

        # Optional Pay & Skip button when player already has enough banked gold
        if self.can_skip and self.phase == "NOTE" and self.hands_t >= 0.75:
            btn_w, btn_h = 278, 34
            btn_rect = pygame.Rect(WIDTH // 2 - btn_w // 2, HEIGHT - 76, btn_w, btn_h)
            self.skip_btn_rect = btn_rect
            pulse = 0.5 + 0.5 * math.sin(self.note_time * 4.2)

            pygame.draw.rect(screen, (10, 12, 10), btn_rect.inflate(4, 4), border_radius=5)
            bsurf = pygame.Surface((btn_rect.w, btn_rect.h), pygame.SRCALPHA)
            bg_col = (44, 98, 56, 244) if self.skip_hovered else (26, 64, 36, 232)
            pygame.draw.rect(bsurf, bg_col, (0, 0, btn_rect.w, btn_rect.h), border_radius=4)
            screen.blit(bsurf, btn_rect.topleft)

            border_col = (
                (255, 234, 134)
                if self.skip_hovered
                else (
                    int(142 + (242 - 142) * pulse),
                    int(224 + (212 - 224) * pulse),
                    int(118 + (108 - 118) * pulse),
                )
            )
            pygame.draw.rect(screen, border_col, btn_rect, width=2, border_radius=4)

            btn_label = f"PAY {self.bill}g & SKIP DAY  [TAB]"
            lbl_col = (255, 248, 212) if self.skip_hovered else (238, 250, 224)
            lbl_shad = self.sub_font.render(btn_label, True, (10, 14, 10))
            lbl_txt = self.sub_font.render(btn_label, True, lbl_col)
            bx = btn_rect.centerx - lbl_txt.get_width() // 2
            by = btn_rect.centery - lbl_txt.get_height() // 2 + 1
            screen.blit(lbl_shad, (bx + 1, by + 1))
            screen.blit(lbl_txt, (bx, by))
        else:
            self.skip_btn_rect = None

        # Prompt at very bottom
        if self.phase == "NOTE" and self.hands_t >= 0.85:
            pulse = 155 + int(math.sin(self.note_time * 5.0) * 80)
            prompt = self.small_font.render("[ CLICK / SPACE TO START DAY ]", True, (242, 224, 188))
            prompt.set_alpha(pulse)
            prompt_y = HEIGHT - 28 if self.can_skip else HEIGHT - 32
            screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, prompt_y))

    def draw(self, screen):
        if not self.active:
            return

        if self.phase in ("NOTE", "NOTE_EXIT"):
            self._draw_bill_note(screen)
            return

        idx = min(len(self.steps) - 1, int(self.timer / self.step_duration))
        local_t = (self.timer % self.step_duration) / self.step_duration
        text = self.steps[idx]
        color = GOLD_COLOR if idx == len(self.steps) - 1 else TEXT_COLOR

        pop = 1.0 + 0.25 * (1.0 - min(1.0, local_t * 3.5))
        alpha = int(255 * (1.0 - max(0.0, (local_t - 0.72) / 0.28)))

        surf = self.big_font.render(text, True, color)
        w = max(1, int(surf.get_width() * pop))
        h = max(1, int(surf.get_height() * pop))
        surf = pygame.transform.smoothscale(surf, (w, h))
        surf.set_alpha(alpha)

        rect = surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        screen.blit(surf, rect)