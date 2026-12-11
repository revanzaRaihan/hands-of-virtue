import os
import math
import colorsys
import pygame
from settings import *
from fonts import get_font
from settings_menu import draw_settings_badge
from ui_theme import UI_DIVIDER_LINE, UI_TEXT_SHADOW, draw_ui_badge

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
    return (WIDTH - 122 - 14 + 22, 12 + 34 + 8 + 17)


def get_settings_ui_rect():
    return pygame.Rect(14, 12, 82, 34)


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

    day_str = f"DAY {round_mgr.round_number}"
    secs = max(0, int(round_mgr.time_left + 0.999))
    timer_str = f"{secs}s"
    timer_color = TIMER_WARN_COLOR if round_mgr.time_left <= 10 else (244, 236, 218)

    day_surf = small_font.render(day_str, True, (236, 224, 198))
    day_shad = small_font.render(day_str, True, UI_TEXT_SHADOW)
    timer_surf = med_font.render(timer_str, True, timer_color)
    timer_shad = med_font.render(timer_str, True, UI_TEXT_SHADOW)
    hg = ui["hourglass_icon"]

    tp_w = max(164, 14 + day_surf.get_width() + 14 + 2 + 10 + hg.get_width() + 8 + timer_surf.get_width() + 14)
    tp_h = 34
    tx = WIDTH - tp_w - margin_r + _slide_offset(slide_progress, 0.00, 180, direction=-1)
    ty = 12
    timer_rect = pygame.Rect(tx, ty, tp_w, tp_h)
    draw_ui_badge(screen, timer_rect)

    day_y = timer_rect.centery - day_surf.get_height() // 2 + 1
    screen.blit(day_shad, (tx + 14 + 1, day_y + 1))
    screen.blit(day_surf, (tx + 14, day_y))

    div_x = tx + 14 + day_surf.get_width() + 12
    pygame.draw.line(screen, UI_DIVIDER_LINE, (div_x, ty + 7), (div_x, ty + tp_h - 8), 2)

    hg_x = div_x + 10
    screen.blit(hg, (hg_x, timer_rect.centery - hg.get_height() // 2))

    timer_x = hg_x + hg.get_width() + 8
    timer_y = timer_rect.centery - timer_surf.get_height() // 2 + 1
    screen.blit(timer_shad, (timer_x + 1, timer_y + 1))
    screen.blit(timer_surf, (timer_x, timer_y))

    funds_str = f"{round_mgr.current_funds()}"
    coin_w = max(122, 12 + ui["coin_icon"].get_width() + 12 + med_font.size(funds_str)[0] + 16)
    coin_h = 34
    cx = WIDTH - coin_w - margin_r + _slide_offset(slide_progress, 0.08, 180, direction=-1)
    cy = ty + tp_h + 8
    coin_rect = pygame.Rect(cx, cy, coin_w, coin_h)
    draw_ui_badge(
        screen,
        coin_rect,
        label=funds_str,
        font=med_font,
        icon=ui["coin_icon"],
        rim=(196, 162, 100),
        text_col=GOLD_COLOR,
        align="right",
    )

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