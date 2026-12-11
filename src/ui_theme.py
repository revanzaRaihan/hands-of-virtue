"""Unified dark-fantasy pixel-art UI system for Hands of Virtue.

Single source of truth for all interactive buttons, panels, HUD badges,
row highlights, and ornamental dividers across Start Screen, Settings,
HUD, Prologue, Guild, Skill Tome, Unlock Popup, and Game Over.
"""

import math

try:
    import pygame
except ImportError:
    pygame = None


# ---------------------------------------------------------------------------
# Shared Dark-Fantasy Obsidian / Weathered Bone / Antique Brass Palette
# ---------------------------------------------------------------------------

UI_OUTER_INK = (8, 6, 9)
UI_TEXT_SHADOW = (8, 6, 9)

UI_PANEL_BG = (15, 12, 15, 236)
UI_PANEL_RIM_OUTER = (158, 148, 134)
UI_PANEL_RIM_INNER = (68, 60, 56)
UI_PANEL_HIGHLIGHT = (104, 88, 72, 135)
UI_RIVET_FILL = (218, 194, 144)
UI_RIVET_BORDER = (34, 24, 18)

UI_DIVIDER_LINE = (128, 106, 78)
UI_DIVIDER_GEM_FILL = (138, 42, 34)
UI_DIVIDER_GEM_RIM = (218, 184, 118)

# Button palette table: variant -> (normal_state, hover_state)
# Every state defines:
#   bg: RGBA fill
#   top_hl: RGBA 2px inner top bevel highlight
#   bot_sh: RGBA 2px inner bottom shadow
#   rim: RGB 2px outer frame
#   inner: RGB 1px inner trim
#   stud: RGB 2x2 pixel corner studs
#   text: RGB label color
_BUTTON_STYLES = {
    "default": {
        "normal": {
            "bg": (22, 18, 21, 228),
            "top_hl": (66, 56, 54, 150),
            "bot_sh": (10, 8, 11, 185),
            "rim": (152, 144, 134),
            "inner": (68, 60, 58),
            "stud": (176, 164, 148),
            "text": (228, 220, 206),
        },
        "hover": {
            "bg": (48, 38, 36, 244),
            "top_hl": (118, 96, 76, 175),
            "bot_sh": (16, 11, 12, 195),
            "rim": (236, 206, 134),
            "inner": (124, 100, 68),
            "stud": (250, 232, 174),
            "text": (252, 244, 224),
        },
    },
    "primary": {
        "normal": {
            "bg": (42, 30, 22, 236),
            "top_hl": (98, 72, 46, 165),
            "bot_sh": (16, 10, 8, 195),
            "rim": (196, 162, 100),
            "inner": (98, 74, 46),
            "stud": (228, 196, 128),
            "text": (244, 232, 204),
        },
        "hover": {
            "bg": (68, 48, 30, 246),
            "top_hl": (146, 110, 62, 185),
            "bot_sh": (22, 14, 10, 200),
            "rim": (248, 218, 136),
            "inner": (148, 114, 66),
            "stud": (255, 242, 192),
            "text": (255, 248, 226),
        },
    },
    "positive": {
        "normal": {
            "bg": (26, 44, 30, 236),
            "top_hl": (66, 98, 66, 155),
            "bot_sh": (10, 18, 12, 195),
            "rim": (132, 170, 114),
            "inner": (62, 86, 56),
            "stud": (168, 204, 142),
            "text": (230, 242, 220),
        },
        "hover": {
            "bg": (40, 66, 44, 246),
            "top_hl": (96, 138, 92, 175),
            "bot_sh": (14, 26, 16, 200),
            "rim": (236, 212, 132),
            "inner": (104, 138, 86),
            "stud": (250, 236, 178),
            "text": (252, 248, 228),
        },
    },
    "danger": {
        "normal": {
            "bg": (52, 20, 22, 236),
            "top_hl": (108, 46, 46, 160),
            "bot_sh": (20, 8, 10, 200),
            "rim": (164, 80, 74),
            "inner": (92, 40, 38),
            "stud": (204, 118, 104),
            "text": (242, 222, 214),
        },
        "hover": {
            "bg": (84, 30, 32, 246),
            "top_hl": (152, 66, 62, 180),
            "bot_sh": (28, 10, 12, 205),
            "rim": (242, 148, 124),
            "inner": (142, 62, 56),
            "stud": (255, 204, 176),
            "text": (255, 242, 232),
        },
    },
    "disabled": {
        "normal": {
            "bg": (22, 19, 20, 208),
            "top_hl": (44, 38, 38, 115),
            "bot_sh": (10, 8, 10, 165),
            "rim": (86, 78, 72),
            "inner": (46, 40, 38),
            "stud": (98, 88, 80),
            "text": (136, 126, 116),
        },
        "hover": {
            "bg": (22, 19, 20, 208),
            "top_hl": (44, 38, 38, 115),
            "bot_sh": (10, 8, 10, 165),
            "rim": (86, 78, 72),
            "inner": (46, 40, 38),
            "stud": (98, 88, 80),
            "text": (136, 126, 116),
        },
    },
}

VALID_VARIANTS = tuple(_BUTTON_STYLES.keys())


def get_button_style(variant="default", hovered=False, disabled=False):
    """Pure style resolver for unified dark-fantasy pixel buttons."""
    if disabled:
        return dict(_BUTTON_STYLES["disabled"]["normal"])
    key = variant if variant in _BUTTON_STYLES else "default"
    state = "hover" if hovered else "normal"
    return dict(_BUTTON_STYLES[key][state])


def _draw_pixel_frame(screen, rect, bg, top_hl, bot_sh, rim, inner, stud=None, outer_ink=UI_OUTER_INK):
    """Draw the signature crisp square RPG double-frame (zero fuzzy border_radius)."""
    if rect.w <= 0 or rect.h <= 0:
        return

    # 1. Outer 2px dark ink outline with stepped 2px pixel corners
    ox, oy, ow, oh = rect.x - 2, rect.y - 2, rect.w + 4, rect.h + 4
    pygame.draw.rect(screen, outer_ink, (ox + 2, oy, ow - 4, oh))
    pygame.draw.rect(screen, outer_ink, (ox, oy + 2, ow, oh - 4))

    # 2. Translucent obsidian / tinted interior with subtle top highlight & bottom shade
    surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    surf.fill(bg)
    if rect.h >= 8 and rect.w >= 8:
        pygame.draw.line(surf, top_hl, (3, 2), (rect.w - 4, 2), 2)
        pygame.draw.line(surf, bot_sh, (3, rect.h - 3), (rect.w - 4, rect.h - 3), 2)
    screen.blit(surf, rect.topleft)

    # 3. Crisp 2px outer metallic/bone rim + 1px inset hairline frame
    pygame.draw.rect(screen, rim, rect, width=2)
    if rect.w >= 12 and rect.h >= 12:
        pygame.draw.rect(screen, inner, rect.inflate(-6, -6), width=1)

    # 4. Tiny 2x2 pixel corner studs for tactile dark-fantasy craft
    if stud is not None and rect.w >= 18 and rect.h >= 18:
        for sx, sy in (
            (rect.left + 3, rect.top + 3),
            (rect.right - 5, rect.top + 3),
            (rect.left + 3, rect.bottom - 5),
            (rect.right - 5, rect.bottom - 5),
        ):
            pygame.draw.rect(screen, stud, (sx, sy, 2, 2))


def draw_ui_panel(screen, rect, rim=UI_PANEL_RIM_OUTER, inner=UI_PANEL_RIM_INNER, bg=UI_PANEL_BG, show_rivets=True):
    """Draw a unified square dark-fantasy RPG modal/menu panel."""
    if pygame is None:
        return
    # Stepped 4px outer ink casing
    ox, oy, ow, oh = rect.x - 4, rect.y - 4, rect.w + 8, rect.h + 8
    pygame.draw.rect(screen, UI_OUTER_INK, (ox + 2, oy, ow - 4, oh))
    pygame.draw.rect(screen, UI_OUTER_INK, (ox, oy + 2, ow, oh - 4))

    panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    panel.fill(bg)
    if rect.w >= 16 and rect.h >= 16:
        pygame.draw.line(panel, UI_PANEL_HIGHLIGHT, (4, 3), (rect.w - 5, 3), 2)
    screen.blit(panel, rect.topleft)

    pygame.draw.rect(screen, rim, rect, width=2)
    pygame.draw.rect(screen, inner, rect.inflate(-8, -8), width=1)

    if show_rivets and rect.w >= 48 and rect.h >= 48:
        for rx, ry in (
            (rect.left + 8, rect.top + 8),
            (rect.right - 12, rect.top + 8),
            (rect.left + 8, rect.bottom - 12),
            (rect.right - 12, rect.bottom - 12),
        ):
            pygame.draw.rect(screen, UI_RIVET_BORDER, (rx - 1, ry - 1, 6, 6))
            pygame.draw.rect(screen, UI_RIVET_FILL, (rx, ry, 4, 4))


def draw_ui_divider(screen, x1, x2, y, cx=None, show_diamond=True):
    """Draw a crisp horizontal brass rule with an optional pixel crimson diamond."""
    if pygame is None:
        return
    if not show_diamond:
        pygame.draw.line(screen, UI_DIVIDER_LINE, (x1, y), (x2, y), 2)
        return
    mid = (x1 + x2) // 2 if cx is None else cx
    pygame.draw.line(screen, UI_DIVIDER_LINE, (x1, y), (mid - 14, y), 2)
    pygame.draw.line(screen, UI_DIVIDER_LINE, (mid + 14, y), (x2, y), 2)
    pts = [(mid, y - 5), (mid + 5, y), (mid, y + 5), (mid - 5, y)]
    pygame.draw.polygon(screen, UI_DIVIDER_GEM_FILL, pts)
    pygame.draw.polygon(screen, UI_DIVIDER_GEM_RIM, pts, 1)


def draw_ui_row_highlight(screen, rect, time_sec=0.0, accent=None):
    """Draw the unified pulsing selection highlight inside RPG menus & lists."""
    if pygame is None:
        return
    pulse = 74 + int(math.sin(time_sec * 4.2) * 14)
    hi = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    fill_rgb = accent if accent is not None else (126, 108, 92)
    hi.fill((*fill_rgb, max(32, min(140, pulse))))
    screen.blit(hi, rect.topleft)
    pygame.draw.rect(screen, (206, 186, 146), rect, width=1)
    # Tiny left brass pip indicator
    pygame.draw.rect(screen, (238, 206, 134), (rect.left + 2, rect.top + 4, 2, max(4, rect.h - 8)))


def draw_ui_badge(screen, rect, label="", font=None, icon=None, rim=None, text_col=(242, 232, 206), align="left"):
    """Draw a non-interactive HUD / Guild / Tome info badge matching the unified button frame."""
    if pygame is None:
        return
    st = get_button_style("default", hovered=False, disabled=False)
    use_rim = rim if rim is not None else st["rim"]
    _draw_pixel_frame(
        screen,
        rect,
        bg=st["bg"],
        top_hl=st["top_hl"],
        bot_sh=st["bot_sh"],
        rim=use_rim,
        inner=st["inner"],
        stud=None,
    )

    if icon is not None:
        ix = rect.x + 11
        iy = rect.centery - icon.get_height() // 2
        screen.blit(icon, (ix, iy))

    if label and font is not None:
        shad = font.render(label, True, UI_TEXT_SHADOW)
        txt = font.render(label, True, text_col)
        ty = rect.centery - txt.get_height() // 2 + 1
        if align == "right":
            tx = rect.right - txt.get_width() - 14
        elif align == "center":
            tx = rect.centerx - txt.get_width() // 2
        else:
            tx = rect.x + (11 + icon.get_width() + 9 if icon is not None else 12)
        screen.blit(shad, (tx + 1, ty + 1))
        screen.blit(txt, (tx, ty))


def draw_ui_button(
    screen,
    rect,
    label="",
    font=None,
    variant="default",
    hovered=False,
    disabled=False,
    icon=None,
    icon_fn=None,
    align="center",
    right_tag=None,
    right_tag_font=None,
    right_tag_col=None,
):
    """Draw any interactive button in Hands of Virtue with consistent pixel-art styling."""
    if pygame is None:
        return
    st = get_button_style(variant=variant, hovered=hovered, disabled=disabled)
    _draw_pixel_frame(
        screen,
        rect,
        bg=st["bg"],
        top_hl=st["top_hl"],
        bot_sh=st["bot_sh"],
        rim=st["rim"],
        inner=st["inner"],
        stud=st["stud"] if (hovered and not disabled) else None,
    )

    content_left = rect.x + 10
    if icon is not None:
        if label:
            ix = rect.x + 11
            content_left = ix + icon.get_width() + 8
        else:
            ix = rect.centerx - icon.get_width() // 2
        iy = rect.centery - icon.get_height() // 2
        screen.blit(icon, (ix, iy))
    elif icon_fn is not None:
        if label:
            icx = rect.x + 19
            content_left = rect.x + 35
        else:
            icx = rect.centerx
        icon_fn(screen, icx, rect.centery, st["text"])

    if label and font is not None:
        shad = font.render(label, True, UI_TEXT_SHADOW)
        txt = font.render(label, True, st["text"])
        ty = rect.centery - txt.get_height() // 2 + 1
        if align == "left":
            tx = content_left
        elif icon is not None or icon_fn is not None:
            avail_w = max(0, (rect.right - 8) - content_left)
            tx = content_left + max(0, (avail_w - txt.get_width()) // 2)
        else:
            tx = rect.centerx - txt.get_width() // 2
        screen.blit(shad, (tx + 1, ty + 1))
        screen.blit(txt, (tx, ty))

    if right_tag and right_tag_font is not None:
        tag_col = right_tag_col if right_tag_col is not None else st["rim"]
        t_shad = right_tag_font.render(right_tag, True, UI_TEXT_SHADOW)
        t_txt = right_tag_font.render(right_tag, True, tag_col)
        tx = rect.right - t_txt.get_width() - 10
        ty = rect.centery - t_txt.get_height() // 2 + 1
        screen.blit(t_shad, (tx + 1, ty + 1))
        screen.blit(t_txt, (tx, ty))
