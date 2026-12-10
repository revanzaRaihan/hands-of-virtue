import os
try:
    import pygame
except ImportError:
    pygame = None
from settings import ASSETS_DIR

_cache = {}
_fonts = {"regular": None, "bold": None}
_searched = False


def _find_fonts():
    global _searched
    if _searched:
        return
    _searched = True

    search_dirs = [
        os.path.join(ASSETS_DIR, "fonts"),
        ASSETS_DIR,
    ]
    candidates = []
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            low = fname.lower()
            if low.endswith((".ttf", ".otf")) and "ari-w9500" in low:
                candidates.append((low, os.path.join(d, fname)))

    if not candidates:
        return

    for low, path in candidates:
        if "bold" in low and _fonts["bold"] is None:
            _fonts["bold"] = path
        elif "display" not in low and "condensed" not in low and "bold" not in low and _fonts["regular"] is None:
            _fonts["regular"] = path

    if _fonts["regular"] is None:
        _fonts["regular"] = candidates[0][1]
    if _fonts["bold"] is None:
        _fonts["bold"] = _fonts["regular"]


def get_font(size, bold=False):
    key = (size, bold)
    if key in _cache:
        return _cache[key]

    _find_fonts()
    path = _fonts["bold"] if bold else _fonts["regular"]
    if path:
        font = pygame.font.Font(path, size)
    else:
        font = pygame.font.SysFont("consolas", size, bold=bold)

    _cache[key] = font
    return font