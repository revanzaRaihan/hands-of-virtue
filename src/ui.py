import os
import math
import colorsys
import pygame
from settings import *
from fonts import get_font
from settings_menu import draw_settings_badge

_assets = None


def _load_ui_assets():
    global _assets
    if _assets is not None:
        return _assets
    _assets = {
        "coin_pill": pygame.image.load(os.path.join(ASSETS_DIR, "ui_coin_pill.png")).convert_alpha(),
        "timer_panel": pygame.image.load(os.path.join(ASSETS_DIR, "ui_timer_panel.png")).convert_alpha(),
        "modal_panel": pygame.image.load(os.path.join(ASSETS_DIR, "ui_modal_panel.png")).convert_alpha(),
        "coin_icon": pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_coin.png")).convert_alpha(),
        "hourglass_icon": pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_hourglass.png")).convert_alpha(),
        "tiny_font": get_font(10, bold=True),
        "small_font": get_font(14, bold=True),
        "med_font": get_font(16, bold=True),
        "big_font": get_font(20, bold=True),
        "px_num_font": get_font(24, bold=True),
        "px_tag_font": get_font(11, bold=True),
        "px_sub_font": get_font(8, bold=True),
    }
    return _assets


def get_coin_ui_pos():
    return (WIDTH - 116 - 14 + 19, 12 + 32 + 8 + 18)


def get_settings_ui_rect():
    return pygame.Rect(14, 12, 82, 34)


def get_skip_day_ui_rect():
    return pygame.Rect(WIDTH - 132 - 14, 124, 132, 30)


def _slide_offset(progress, delay=0.0, distance=180, direction=1):
    if progress >= 1.0:
        return 0
    t = max(0.0, min(1.0, (progress - delay) / max(0.01, 1.0 - delay)))
    eased = 1.0 - (1.0 - t) ** 3
    return int(-distance * (1.0 - eased) * direction)


def _get_combo_palette(combo, time_sec):
    if combo <= 3:
        main = (96, 224, 88)
        highlight = (182, 255, 162)
    elif combo <= 5:
        main = (186, 238, 68)
        highlight = (234, 255, 152)
    elif combo <= 7:
        main = (255, 218, 56)
        highlight = (255, 248, 164)
    else:
        hue = (time_sec * 0.85) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.82, 1.0)
        main = (int(r * 255), int(g * 255), int(b * 255))
        r2, g2, b2 = colorsys.hsv_to_rgb((hue + 0.14) % 1.0, 0.45, 1.0)
        highlight = (int(r2 * 255), int(g2 * 255), int(b2 * 255))
    return main, highlight


def _pixel_outline(surf, outline_color=(12, 14, 16), thickness=2):
    w, h = surf.get_size()
    out = pygame.Surface((w + thickness * 2, h + thickness * 2), pygame.SRCALPHA)
    mask = pygame.mask.from_surface(surf)
    outline_surf = mask.to_surface(setcolor=outline_color, unsetcolor=(0, 0, 0, 0))

    for ox in range(-thickness, thickness + 1):
        for oy in range(-thickness, thickness + 1):
            if ox != 0 or oy != 0:
                out.blit(outline_surf, (ox + thickness, oy + thickness))

    out.blit(surf, (thickness, thickness))
    return out


def _draw_combo_pixel(screen, ui, round_mgr):
    if round_mgr.combo < 2:
        return

    t = pygame.time.get_ticks() / 1000.0
    main_col, hi_col = _get_combo_palette(round_mgr.combo, t)

    mult = round_mgr.get_multiplier()
    mult_str = f"x{mult:.1f}!" if mult % 1 != 0 else f"x{int(mult)}!"

    pw, ph = 68, 54
    canvas = pygame.Surface((pw, ph), pygame.SRCALPHA)

    pygame.draw.polygon(canvas, (12, 14, 16, 255), [
        (7, 29),
        (54, 24),
        (48, 48),
        (3, 45),
    ])

    raw_num = ui["px_num_font"].render(str(round_mgr.combo), False, main_col)
    rot_num = pygame.transform.rotate(raw_num, 10)
    outlined_num = _pixel_outline(rot_num, (12, 14, 16), thickness=2)
    canvas.blit(outlined_num, (8, 1))

    pygame.draw.line(canvas, (12, 14, 16), (13, 12), (31, 6), 1)

    raw_tag = ui["px_tag_font"].render(mult_str, False, hi_col)
    rot_tag = pygame.transform.rotate(raw_tag, 18)
    outlined_tag = _pixel_outline(rot_tag, (12, 14, 16), thickness=2)
    canvas.blit(outlined_tag, (29, 17))

    score_surf = ui["px_sub_font"].render(f"{round_mgr.combo_coins:05d}", False, (245, 248, 242))
    canvas.blit(score_surf, (9, 34))

    ratio = max(0.0, round_mgr.combo_timer / round_mgr.combo_duration)
    bar_x, bar_y, bar_w, bar_h = 9, 43, 34, 3
    pygame.draw.rect(canvas, (34, 38, 42), (bar_x, bar_y, bar_w, bar_h))
    if ratio > 0:
        fill_w = max(1, int(bar_w * ratio))
        pygame.draw.rect(canvas, main_col, (bar_x, bar_y, fill_w, bar_h))
        pygame.draw.rect(canvas, hi_col, (bar_x, bar_y, fill_w, 1))

    scale = 3.0 + round_mgr.combo_pop * 0.55
    scaled = pygame.transform.scale(canvas, (int(pw * scale), int(ph * scale)))

    base_w = int(pw * 3.0)
    cx = 16 + (base_w - scaled.get_width()) // 2
    cy = (HEIGHT // 2) - (scaled.get_height() // 2)
    screen.blit(scaled, (cx, cy))


def draw_hud(
    screen,
    font,
    round_mgr,
    damage=None,
    slide_progress=1.0,
    settings_hovered=False,
    skip_hovered=False,
):
    if slide_progress <= 0.0:
        return

    ui = _load_ui_assets()
    small_font = ui["small_font"]
    med_font = ui["med_font"]

    margin_r = 14

    s_rect = get_settings_ui_rect().copy()
    s_rect.x += _slide_offset(slide_progress, 0.04, 160, direction=1)
    draw_settings_badge(screen, s_rect, hovered=settings_hovered, label="ESC", font=ui["small_font"])

    tp = ui["timer_panel"]
    tx = WIDTH - tp.get_width() - margin_r + _slide_offset(slide_progress, 0.00, 180, direction=-1)
    ty = 12
    screen.blit(tp, (tx, ty))

    day_text = small_font.render(f"DAY {round_mgr.round_number}", True, (220, 205, 175))
    screen.blit(day_text, (tx + 12, ty + (tp.get_height() - day_text.get_height()) // 2 + 1))

    div_x = tx + 68
    pygame.draw.line(screen, (110, 95, 85), (div_x, ty + 7), (div_x, ty + tp.get_height() - 8), 2)

    hg = ui["hourglass_icon"]
    screen.blit(hg, (div_x + 10, ty + (tp.get_height() - hg.get_height()) // 2))

    timer_color = TIMER_WARN_COLOR if round_mgr.time_left <= 10 else TEXT_COLOR
    secs = max(0, int(round_mgr.time_left + 0.999))
    timer_text = med_font.render(f"{secs}s", True, timer_color)
    screen.blit(timer_text, (div_x + 34, ty + (tp.get_height() - timer_text.get_height()) // 2 + 1))

    pill = ui["coin_pill"]
    cx = WIDTH - pill.get_width() - margin_r + _slide_offset(slide_progress, 0.08, 180, direction=-1)
    cy = ty + tp.get_height() + 8
    screen.blit(pill, (cx, cy))
    screen.blit(ui["coin_icon"], (cx + 8, cy + (pill.get_height() - 22) // 2))

    coins_surf = med_font.render(f"{round_mgr.current_funds()}", True, (255, 255, 255))
    text_x = cx + 36 + (pill.get_width() - 44 - coins_surf.get_width()) // 2
    text_y = cy + (pill.get_height() - coins_surf.get_height()) // 2 + 1
    screen.blit(coins_surf, (text_x, text_y))

    # Live bill urgency badge right beneath the coin pill
    bill_covered = round_mgr.current_funds() >= round_mgr.bill
    bill_str = f"PAID {round_mgr.bill}g" if bill_covered else f"DUE {round_mgr.bill}g"
    bill_col = PASS_COLOR if bill_covered else (255, 198, 134)
    bill_surf = ui["small_font"].render(bill_str, True, bill_col)
    bw = max(pill.get_width(), bill_surf.get_width() + 20)
    bh = 24
    bx = WIDTH - bw - margin_r + _slide_offset(slide_progress, 0.14, 180, direction=-1)
    by = cy + pill.get_height() + 6
    brect = pygame.Rect(bx, by, bw, bh)

    pygame.draw.rect(screen, (14, 10, 10), brect.inflate(4, 4), border_radius=5)
    bsurf = pygame.Surface((brect.w, brect.h), pygame.SRCALPHA)
    bg_rgba = (24, 46, 28, 224) if bill_covered else (48, 22, 20, 224)
    border_col = PASS_COLOR if bill_covered else (204, 86, 68)
    pygame.draw.rect(bsurf, bg_rgba, (0, 0, brect.w, brect.h), border_radius=4)
    screen.blit(bsurf, brect.topleft)
    pygame.draw.rect(screen, border_col, brect, width=2, border_radius=4)
    screen.blit(
        bill_surf,
        (brect.centerx - bill_surf.get_width() // 2, brect.centery - bill_surf.get_height() // 2 + 1),
    )

    if round_mgr.can_skip_day() and round_mgr.state in ("INTRO", "PLAYING"):
        srect = get_skip_day_ui_rect().copy()
        srect.x += _slide_offset(slide_progress, 0.20, 180, direction=-1)
        t_now = pygame.time.get_ticks() / 1000.0
        pulse = 0.5 + 0.5 * math.sin(t_now * 4.5)

        pygame.draw.rect(screen, (10, 12, 10), srect.inflate(4, 4), border_radius=5)
        ssurf = pygame.Surface((srect.w, srect.h), pygame.SRCALPHA)
        bg_col = (44, 96, 56, 242) if skip_hovered else (26, 62, 36, 230)
        pygame.draw.rect(ssurf, bg_col, (0, 0, srect.w, srect.h), border_radius=4)
        screen.blit(ssurf, srect.topleft)

        if skip_hovered:
            b_col = (255, 234, 134)
        else:
            b_col = (
                int(142 + (242 - 142) * pulse),
                int(224 + (212 - 224) * pulse),
                int(118 + (108 - 118) * pulse),
            )
        pygame.draw.rect(screen, b_col, srect, width=2, border_radius=4)

        lbl_col = (255, 248, 212) if skip_hovered else (238, 250, 226)
        lbl_shad = ui["small_font"].render("SKIP DAY >>", True, (10, 14, 10))
        lbl_txt = ui["small_font"].render("SKIP DAY >>", True, lbl_col)
        lx = srect.centerx - lbl_txt.get_width() // 2
        ly = srect.centery - lbl_txt.get_height() // 2 + 1
        screen.blit(lbl_shad, (lx + 1, ly + 1))
        screen.blit(lbl_txt, (lx, ly))

        hint_shad = ui["tiny_font"].render("[TAB] PAY & SKIP", True, (10, 12, 10))
        hint_txt = ui["tiny_font"].render("[TAB] PAY & SKIP", True, (218, 232, 206))
        hx = srect.centerx - hint_txt.get_width() // 2
        hy = srect.bottom + 4
        screen.blit(hint_shad, (hx + 1, hy + 1))
        screen.blit(hint_txt, (hx, hy))

    _draw_combo_pixel(screen, ui, round_mgr)


def draw_round_end(screen, font, round_mgr):
    ui = _load_ui_assets()
    big_font = ui["big_font"]
    small_font = ui["small_font"]

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 165))
    screen.blit(overlay, (0, 0))

    panel = ui["modal_panel"]
    px = (WIDTH - panel.get_width()) // 2
    py = (HEIGHT - panel.get_height()) // 2
    screen.blit(panel, (px, py))

    title = big_font.render(f"DAY {round_mgr.round_number} CLEARED", True, PASS_COLOR)
    earned = small_font.render(f"Earned: +{round_mgr.round_coins}g  |  Bill: -{round_mgr.bill}g", True, TEXT_COLOR)
    bank = small_font.render(f"Banked: {round_mgr.total_coins}g", True, GOLD_COLOR)
    prompt = small_font.render("[ SPACE ] Next Day", True, PASS_COLOR)

    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, py + 22))
    screen.blit(earned, (WIDTH // 2 - earned.get_width() // 2, py + 64))
    screen.blit(bank, (WIDTH // 2 - bank.get_width() // 2, py + 90))
    screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, py + 128))


def draw_game_over(screen, font, round_mgr):
    ui = _load_ui_assets()
    big_font = ui["big_font"]
    small_font = ui["small_font"]

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((20, 0, 0, 185))
    screen.blit(overlay, (0, 0))

    panel = ui["modal_panel"]
    px = (WIDTH - panel.get_width()) // 2
    py = (HEIGHT - panel.get_height()) // 2
    screen.blit(panel, (px, py))

    title = big_font.render("BILL UNPAID", True, FAIL_COLOR)
    summary = small_font.render(f"Needed: {round_mgr.bill}g  |  Had: {round_mgr.total_coins}g", True, TEXT_COLOR)
    reached = small_font.render(f"Reached Day {round_mgr.round_number}", True, GOLD_COLOR)
    prompt = small_font.render("[ SPACE ] Next", True, TEXT_COLOR)

    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, py + 22))
    screen.blit(summary, (WIDTH // 2 - summary.get_width() // 2, py + 64))
    screen.blit(reached, (WIDTH // 2 - reached.get_width() // 2, py + 90))
    screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, py + 128))