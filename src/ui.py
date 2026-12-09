import os
import pygame
from settings import *

_assets = None


def _load_ui_assets():
    global _assets
    if _assets is not None:
        return _assets
    _assets = {
        "coin_panel": pygame.image.load(os.path.join(ASSETS_DIR, "ui_coin_panel.png")).convert_alpha(),
        "timer_panel": pygame.image.load(os.path.join(ASSETS_DIR, "ui_timer_panel.png")).convert_alpha(),
        "modal_panel": pygame.image.load(os.path.join(ASSETS_DIR, "ui_modal_panel.png")).convert_alpha(),
        "coin_icon": pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_coin.png")).convert_alpha(),
        "clock_icon": pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_clock.png")).convert_alpha(),
        "small_font": pygame.font.SysFont("consolas", 13, bold=True),
        "big_font": pygame.font.SysFont("consolas", 22, bold=True),
    }
    return _assets


def _slide_offset(progress, delay=0.0, distance=180, direction=1):
    if progress >= 1.0:
        return 0
    t = max(0.0, min(1.0, (progress - delay) / max(0.01, 1.0 - delay)))
    eased = 1.0 - (1.0 - t) ** 3
    return int(-distance * (1.0 - eased) * direction)


def draw_hud(screen, font, round_mgr, damage=None, slide_progress=1.0):
    if slide_progress <= 0.0:
        return

    ui = _load_ui_assets()
    small_font = ui["small_font"]
    big_font = ui["big_font"]

    # 1. TOP-LEFT: Combined Funds / Bill Progress (only what matters mid-round)
    funds = round_mgr.current_funds()
    bill = round_mgr.bill
    ratio = min(1.0, funds / max(1, bill))
    paid = funds >= bill

    cx = 18 + _slide_offset(slide_progress, 0.00, 260, direction=1)
    cy = 16
    screen.blit(ui["coin_panel"], (cx, cy))
    screen.blit(ui["coin_icon"], (cx + 14, cy + 16))

    val_color = PASS_COLOR if paid else GOLD_COLOR
    val_text = font.render(f"{funds} / {bill}g", True, val_color)
    screen.blit(val_text, (cx + 52, cy + 14))

    # Bill progress bar
    bar_x, bar_y, bar_w, bar_h = cx + 52, cy + 38, 156, 10
    pygame.draw.rect(screen, (26, 18, 16), (bar_x, bar_y, bar_w, bar_h), border_radius=3)
    fill_col = PASS_COLOR if paid else GOLD_COLOR
    if ratio > 0:
        pygame.draw.rect(screen, fill_col, (bar_x, bar_y, int(bar_w * ratio), bar_h), border_radius=3)
    pygame.draw.rect(screen, (16, 12, 12), (bar_x, bar_y, bar_w, bar_h), width=2, border_radius=3)

    # 2. TOP-CENTER: Timer + Round Badge
    tp = ui["timer_panel"]
    tx = (WIDTH - tp.get_width()) // 2
    ty = 16 + _slide_offset(slide_progress, 0.08, 120, direction=1)
    screen.blit(tp, (tx, ty))
    screen.blit(ui["clock_icon"], (tx + 14, ty + 15))

    timer_color = TIMER_WARN_COLOR if round_mgr.time_left <= 10 else TEXT_COLOR
    timer_text = big_font.render(f"{round_mgr.time_left:04.1f}s", True, timer_color)
    screen.blit(timer_text, (tx + 52, ty + 11))

    round_text = small_font.render(f"ROUND {round_mgr.round_number}", True, (210, 195, 165))
    screen.blit(round_text, (tx + 54, ty + 36))


def draw_round_end(screen, font, round_mgr):
    ui = _load_ui_assets()
    big_font = ui["big_font"]

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 165))
    screen.blit(overlay, (0, 0))

    panel = ui["modal_panel"]
    px = (WIDTH - panel.get_width()) // 2
    py = (HEIGHT - panel.get_height()) // 2
    screen.blit(panel, (px, py))

    title = big_font.render(f"ROUND {round_mgr.round_number} CLEARED", True, PASS_COLOR)
    earned = font.render(f"Earned: +{round_mgr.round_coins}g   |   Bill: -{round_mgr.bill}g", True, TEXT_COLOR)
    bank = font.render(f"Banked: {round_mgr.total_coins}g", True, GOLD_COLOR)
    prompt = font.render("[ SPACE ] Next Round", True, PASS_COLOR)

    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, py + 28))
    screen.blit(earned, (WIDTH // 2 - earned.get_width() // 2, py + 76))
    screen.blit(bank, (WIDTH // 2 - bank.get_width() // 2, py + 106))
    screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, py + 152))


def draw_game_over(screen, font, round_mgr):
    ui = _load_ui_assets()
    big_font = ui["big_font"]

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((20, 0, 0, 185))
    screen.blit(overlay, (0, 0))

    panel = ui["modal_panel"]
    px = (WIDTH - panel.get_width()) // 2
    py = (HEIGHT - panel.get_height()) // 2
    screen.blit(panel, (px, py))

    title = big_font.render("BILL UNPAID", True, FAIL_COLOR)
    summary = font.render(f"Needed: {round_mgr.bill}g   |   Had: {round_mgr.total_coins}g", True, TEXT_COLOR)
    reached = font.render(f"Reached Round {round_mgr.round_number}", True, GOLD_COLOR)
    prompt = font.render("[ R ] Restart", True, TEXT_COLOR)

    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, py + 28))
    screen.blit(summary, (WIDTH // 2 - summary.get_width() // 2, py + 76))
    screen.blit(reached, (WIDTH // 2 - reached.get_width() // 2, py + 106))
    screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, py + 152))