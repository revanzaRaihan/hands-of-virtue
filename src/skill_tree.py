import os
import json
import math
try:
    import pygame
except ImportError:
    pygame = None
from settings import (
    WIDTH,
    HEIGHT,
    ASSETS_DIR,
    GOLD_COLOR,
    PASS_COLOR,
    FAIL_COLOR,
    TEXT_COLOR,
    BASE_COMBO_DURATION,
)
from fonts import get_font
from audio import audio


class TomeNode:
    def __init__(
        self,
        node_id,
        name,
        desc,
        poem,
        pos,
        cost,
        parents=None,
        tier="minor",  # "root", "minor", "major"
        stats=None,
    ):
        self.id = node_id
        self.name = name
        self.desc = desc
        self.poem = poem
        self.x, self.y = pos
        self.cost = cost
        self.parents = parents or []
        self.tier = tier
        self.stats = stats or {}
        self.bought = False
        self.radius = 23 if tier == "major" else (20 if tier == "root" else 17)
        self.pop = 0.0

    def is_hovered(self, mouse_pos):
        return math.hypot(mouse_pos[0] - self.x, mouse_pos[1] - self.y) <= self.radius + 6


def build_skill_pathways():
    return [
        {
            "id": "consumption",
            "name": "CONSUMPTION",
            "pages": ("I", "II"),
            "accent": (196, 134, 34),
            "ink": (124, 74, 18),
            "lore": (
                "Before coin had a face, the first guilds weighed marrow and "
                "slime-amber on iron scales. Consumption was never greed—it was "
                "the hunger that kept the lanterns lit when the old kingdoms sank."
            ),
            "nodes": [
                TomeNode(
                    "c_root", "GILDED PALM", "+12% Coin Value",
                    "\"The first coin was hammered from a fallen star's quiet ember.\"",
                    (375, 515), cost=48, parents=[], tier="root",
                    stats={"coin_mult": 0.12},
                ),
                TomeNode(
                    "c_mag1", "AMBER PULL", "Coins fly to bank 35% faster",
                    "\"Everything borrowed from the earth longs to return to a hand.\"",
                    (250, 445), cost=75, parents=["c_root"], tier="minor",
                    stats={"magnet_mult": 0.35},
                ),
                TomeNode(
                    "c_val1", "CLEAN EXTRACTION", "+15% Coin Value",
                    "\"Wipe away the mire, and even mud remembers it was gold.\"",
                    (500, 445), cost=105, parents=["c_root"], tier="minor",
                    stats={"coin_mult": 0.15},
                ),
                TomeNode(
                    "c_mag2", "TIDE OF COPPER", "Coins fly to bank 50% faster",
                    "\"Rivers once ran with silver until the valley forgot its name.\"",
                    (230, 325), cost=160, parents=["c_mag1"], tier="minor",
                    stats={"magnet_mult": 0.50},
                ),
                TomeNode(
                    "c_val2", "TAX OF THE HOLLOW", "+18% Coin Value",
                    "\"Every statue was built to hold a debt no king could pay.\"",
                    (375, 365), cost=210, parents=["c_mag1", "c_val1"], tier="minor",
                    stats={"coin_mult": 0.18},
                ),
                TomeNode(
                    "c_val3", "ROYAL RESIDUE", "+22% Coin Value",
                    "\"Slimes digest the ruins, yet cannot stomach a crown.\"",
                    (520, 325), cost=330, parents=["c_val1"], tier="minor",
                    stats={"coin_mult": 0.22},
                ),
                TomeNode(
                    "c_key", "MAW OF AVARICE", "+38% Coin Value & +45% Pull Speed",
                    "\"When the world was young, hunger itself wore a golden veil.\"",
                    (375, 222), cost=660, parents=["c_mag2", "c_val2", "c_val3"], tier="major",
                    stats={"coin_mult": 0.38, "magnet_mult": 0.45},
                ),
            ],
        },
        {
            "id": "comprehension",
            "name": "COMPREHENSION",
            "pages": ("III", "IV"),
            "accent": (58, 128, 168),
            "ink": (34, 82, 114),
            "lore": (
                "The hourglasses of the Guild do not measure hours; they trap "
                "the breath between dusk and dawn. Those who walk Comprehension "
                "learn to stretch a single heartbeat until the sun forgets to fall."
            ),
            "nodes": [
                TomeNode(
                    "k_root", "GLASSGRAIN", "+2s Day Duration",
                    "\"Time was once a still lake before the first bell cracked it.\"",
                    (375, 515), cost=48, parents=[], tier="root",
                    stats={"time": 2.0},
                ),
                TomeNode(
                    "k_cmb1", "LINGERING ECHO", "+0.35s Combo Window",
                    "\"A rhythm remembered outlives the hand that struck it.\"",
                    (255, 455), cost=80, parents=["k_root"], tier="minor",
                    stats={"combo_time": 0.35},
                ),
                TomeNode(
                    "k_tim1", "SLOW HORIZON", "+2.5s Day Duration",
                    "\"The sky only darkens when the watchers stop counting.\"",
                    (495, 455), cost=110, parents=["k_root"], tier="minor",
                    stats={"time": 2.5},
                ),
                TomeNode(
                    "k_mid", "CHRONO THREAD", "+2s Day & +0.35s Combo Window",
                    "\"We stitched yesterday to tomorrow with a needle of brass.\"",
                    (375, 368), cost=195, parents=["k_cmb1", "k_tim1"], tier="minor",
                    stats={"time": 2.0, "combo_time": 0.35},
                ),
                TomeNode(
                    "k_cmb2", "STILLWATER MIND", "+0.45s Combo Window",
                    "\"Between two strikes lies a quiet room where nothing ages.\"",
                    (255, 282), cost=290, parents=["k_mid"], tier="minor",
                    stats={"combo_time": 0.45},
                ),
                TomeNode(
                    "k_tim2", "SECOND SUNDIAL", "+3s Day Duration",
                    "\"Two suns once rose above the forest; one sleeps beneath the moss.\"",
                    (495, 282), cost=360, parents=["k_mid"], tier="minor",
                    stats={"time": 3.0},
                ),
                TomeNode(
                    "k_key", "ETERNAL NOON", "+4.5s Day & +0.65s Combo Window",
                    "\"To comprehend the end is to postpone it forever.\"",
                    (375, 218), cost=700, parents=["k_cmb2", "k_tim2"], tier="major",
                    stats={"time": 4.5, "combo_time": 0.65},
                ),
            ],
        },
        {
            "id": "subjugation",
            "name": "SUBJUGATION",
            "pages": ("V", "VI"),
            "accent": (176, 56, 48),
            "ink": (122, 34, 30),
            "lore": (
                "Stone does not yield to reason. Subjugation is the oldest ink "
                "in this tome—written by gauntleted hands that shattered the "
                "silent idols and left only trembling slimes in their wake."
            ),
            "nodes": [
                TomeNode(
                    "s_root", "IRON KNUCKLE", "+1 Base Punch Damage",
                    "\"Before blades were forged, will alone broke the first wall.\"",
                    (375, 522), cost=44, parents=[], tier="root",
                    stats={"damage": 1},
                ),
                TomeNode(
                    "s_crit1", "KEEN EYE", "+10% Crit Chance (2x DMG)",
                    "\"Every monument hides a hairline fracture from its birth.\"",
                    (292, 452), cost=85, parents=["s_root"], tier="minor",
                    stats={"crit": 0.10},
                ),
                TomeNode(
                    "s_dmg1", "HEAVY GAUNTLET", "+2 Base Punch Damage",
                    "\"Weight is honesty; the earth never lies about what falls.\"",
                    (458, 452), cost=100, parents=["s_root"], tier="minor",
                    stats={"damage": 2},
                ),
                # --- Branch 1 (Left Wing): Rapid Punch Pathway ---
                TomeNode(
                    "s_rap1", "RAPID PUNCH", "Hold Click: Auto-Punch (4.8/s)",
                    "\"One strike asks a question; a dozen leave no stone to answer.\"",
                    (200, 392), cost=165, parents=["s_crit1"], tier="minor",
                    stats={"rapid_rate": 4.8},
                ),
                TomeNode(
                    "s_rap2", "BLITZ CADENCE", "+1.6/s Rapid Punch Speed",
                    "\"When breath and gauntlet lock in step, thunder forgets to pause.\"",
                    (196, 304), cost=310, parents=["s_rap1"], tier="minor",
                    stats={"rapid_rate": 1.6},
                ),
                TomeNode(
                    "s_rap3", "HUNDRED HANDS", "+1.6/s Rapid Speed & +8% Crit",
                    "\"The idol saw only one wanderer, yet fell beneath an army of fists.\"",
                    (238, 222), cost=620, parents=["s_rap2"], tier="major",
                    stats={"rapid_rate": 1.6, "crit": 0.08},
                ),
                # --- Center Spine: Core Might, Crit & Shockwave ---
                TomeNode(
                    "s_crit2", "RUTHLESS EDGE", "+16% Crit Chance (2x DMG)",
                    "\"Mercy was the first relic lost to the rubble.\"",
                    (375, 384), cost=200, parents=["s_crit1", "s_dmg1"], tier="minor",
                    stats={"crit": 0.16},
                ),
                TomeNode(
                    "s_spl1", "TREMOR", "Splash Hit (65px, 50% DMG)",
                    "\"Strike the root, and the whole canopy shivers.\"",
                    (312, 304), cost=245, parents=["s_crit2"], tier="minor",
                    stats={"splash": 65},
                ),
                TomeNode(
                    "s_dmg2", "BREAKER'S VOW", "+3 Base Punch Damage",
                    "\"The old gods were tall; their statues fell all the louder.\"",
                    (438, 304), cost=295, parents=["s_crit2"], tier="minor",
                    stats={"damage": 3},
                ),
                TomeNode(
                    "s_key", "CATACLYSM FIST", "+3 DMG, +12% Crit & +45px Splash",
                    "\"At the dawn of the world, a single blow parted sky from stone.\"",
                    (375, 212), cost=720, parents=["s_spl1", "s_dmg2"], tier="major",
                    stats={"damage": 3, "crit": 0.12, "splash": 45},
                ),
                # --- Branch 2 (Right Wing): Punch / Click Impact Radius Pathway ---
                TomeNode(
                    "s_rad1", "WIDE IMPACT", "+14px Punch Impact Radius",
                    "\"Even the air around a sworn fist learns to bruise stone.\"",
                    (550, 392), cost=165, parents=["s_dmg1"], tier="minor",
                    stats={"impact_radius": 14},
                ),
                TomeNode(
                    "s_rad2", "CRATER PALM", "+18px Punch Impact Radius",
                    "\"Where an open palm lands, entire packs sink into the turf.\"",
                    (554, 304), cost=315, parents=["s_rad1"], tier="minor",
                    stats={"impact_radius": 18},
                ),
                TomeNode(
                    "s_rad3", "TITAN'S REACH", "+22px Impact Radius & +2 DMG",
                    "\"No distance saves the quarry when the horizon itself closes into a fist.\"",
                    (512, 222), cost=640, parents=["s_rad2"], tier="major",
                    stats={"impact_radius": 22, "damage": 2},
                ),
            ],
        },
    ]


class SkillTree:
    def __init__(self):
        self.spread_img = pygame.image.load(os.path.join(ASSETS_DIR, "tome_spread.png")).convert_alpha()
        self.icon_pouch = pygame.image.load(os.path.join(ASSETS_DIR, "ui_icon_pouch.png")).convert_alpha()
        self.node_icons = {}
        self.node_icons_locked = {}
        self._load_node_icons()

        self.title_font = get_font(22, bold=True)
        self.sub_font = get_font(14, bold=True)
        self.body_font = get_font(14, bold=False)
        self.poem_font = get_font(13, bold=False)
        self.small_font = get_font(12, bold=True)
        self.btn_font = get_font(15, bold=True)
        self.hud_font = get_font(16, bold=True)

        self.active_path = 0
        self.selected_node = None
        self.hovered_node = None
        self.hovered_buy = False
        self.hovered_arrow = 0  # -1 prev, 1 next
        self.time = 0.0

        self.spine_x = WIDTH // 2
        self.page_top = 92
        self.page_h = 524
        self.page_w = 520
        self.left_page_rect = pygame.Rect(self.spine_x - self.page_w, self.page_top, self.page_w, self.page_h)
        self.right_page_rect = pygame.Rect(self.spine_x, self.page_top, self.page_w, self.page_h)

        self.flip_active = False
        self.flip_dir = 1
        self.flip_t = 0.0
        self.flip_dur = 0.54
        self.flip_target = 0
        self.flip_from_left = None
        self.flip_from_right = None
        self.flip_to_left = None
        self.flip_to_right = None

        self.buy_rect = pygame.Rect(720, 526, 360, 42)
        self.prev_page_rect = pygame.Rect(142, 554, 42, 34)
        self.next_page_rect = pygame.Rect(1096, 554, 42, 34)

        self.reset()

    def _load_node_icons(self):
        meta_path = os.path.join(ASSETS_DIR, "skill_icons_sheet.json")
        if not os.path.exists(meta_path):
            return
        with open(meta_path, "r") as f:
            meta = json.load(f)
        sheet = pygame.image.load(os.path.join(ASSETS_DIR, meta["image"])).convert_alpha()
        iw, ih = meta["icon_width"], meta["icon_height"]

        for node_id, pos in meta["icons"].items():
            icon = sheet.subsurface((pos["col"] * iw, pos["row"] * ih, iw, ih)).copy()
            self.node_icons[node_id] = icon

            locked = icon.copy()
            locked.fill((150, 130, 108, 135), special_flags=pygame.BLEND_RGBA_MULT)
            self.node_icons_locked[node_id] = locked

    def reset(self):
        self.active_path = 0
        self.selected_node = None
        self.last_bought_node_id = None
        self.flip_active = False
        self.flip_t = 0.0

        self.pathways = build_skill_pathways()

        self.all_nodes = {}
        for path in self.pathways:
            for node in path["nodes"]:
                self.all_nodes[node.id] = node

    def pop_last_bought_node(self):
        nid = getattr(self, "last_bought_node_id", None)
        self.last_bought_node_id = None
        return nid

    def get_bought_ids(self):
        return sorted(nid for nid, node in self.all_nodes.items() if node.bought)

    def set_bought_ids(self, node_ids):
        self.reset()
        applied = 0
        for nid in node_ids or []:
            node = self.all_nodes.get(nid)
            if node is not None:
                node.bought = True
                applied += 1
        return applied

    def _cur_path(self):
        return self.pathways[self.active_path]

    def _capture_spread_pages(self, path_idx, round_mgr, selected_node=None):
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        surf.blit(self.spread_img, (0, 0))
        self._draw_spread_contents(surf, path_idx, round_mgr, selected_node, interactive=False)
        left_p = surf.subsurface(self.left_page_rect).copy()
        right_p = surf.subsurface(self.right_page_rect).copy()
        return left_p, right_p

    def _start_flip(self, direction, round_mgr):
        if self.flip_active:
            return
        self.flip_active = True
        self.flip_dir = direction
        self.flip_t = 0.0
        self.flip_target = (self.active_path + direction) % len(self.pathways)

        self.flip_from_left, self.flip_from_right = self._capture_spread_pages(
            self.active_path, round_mgr, self.selected_node
        )
        self.flip_to_left, self.flip_to_right = self._capture_spread_pages(
            self.flip_target, round_mgr, None
        )
        self.selected_node = None

    def is_unlocked(self, node):
        if not node.parents:
            return True
        return any(self.all_nodes[pid].bought for pid in node.parents)

    def can_buy(self, node, funds):
        return (not node.bought) and self.is_unlocked(node) and funds >= node.cost

    def _sum_stat(self, key, default=0):
        total = default
        for node in self.all_nodes.values():
            if node.bought and key in node.stats:
                total += node.stats[key]
        return total

    def get_damage(self):
        return int(self._sum_stat("damage", 2))

    def get_crit_chance(self):
        return min(0.90, self._sum_stat("crit", 0.0))

    def get_splash_radius(self):
        return int(self._sum_stat("splash", 0))

    def get_rapid_punch_rate(self):
        return float(self._sum_stat("rapid_rate", 0.0))

    def get_impact_radius(self):
        return int(self._sum_stat("impact_radius", 0))

    def get_round_duration(self, base_duration):
        return base_duration + self._sum_stat("time", 0.0)

    def get_combo_duration(self, base_combo=BASE_COMBO_DURATION):
        return base_combo + self._sum_stat("combo_time", 0.0)

    def get_coin_mult(self):
        return 1.0 + self._sum_stat("coin_mult", 0.0)

    def get_magnet_mult(self):
        return 1.0 + self._sum_stat("magnet_mult", 0.0)

    def update(self, dt, mouse_pos):
        self.time += dt
        prev_node = self.hovered_node
        prev_buy = self.hovered_buy
        prev_arrow = self.hovered_arrow

        self.hovered_node = None
        self.hovered_buy = False
        self.hovered_arrow = 0

        if self.flip_active:
            self.flip_t += dt / self.flip_dur
            if self.flip_t >= 1.0:
                self.active_path = self.flip_target
                self.flip_active = False
                self.flip_t = 0.0
                self.flip_from_left = None
                self.flip_from_right = None
                self.flip_to_left = None
                self.flip_to_right = None
            return

        if self.prev_page_rect.collidepoint(mouse_pos):
            self.hovered_arrow = -1
        elif self.next_page_rect.collidepoint(mouse_pos):
            self.hovered_arrow = 1

        for node in self._cur_path()["nodes"]:
            if node.pop > 0:
                node.pop = max(0.0, node.pop - dt * 5.0)
            if node.is_hovered(mouse_pos):
                self.hovered_node = node

        if self.selected_node and self.buy_rect.collidepoint(mouse_pos):
            self.hovered_buy = True

        if (
            (self.hovered_node is not None and self.hovered_node is not prev_node)
            or (self.hovered_buy and not prev_buy)
            or (self.hovered_arrow != 0 and self.hovered_arrow != prev_arrow)
        ):
            audio.play_hover()

    def handle_click(self, pos, round_mgr):
        self.last_bought_node_id = None
        if self.flip_active:
            return False

        if self.prev_page_rect.collidepoint(pos):
            self._start_flip(-1, round_mgr)
            audio.play("page_flip")
            return True
        if self.next_page_rect.collidepoint(pos):
            self._start_flip(1, round_mgr)
            audio.play("page_flip")
            return True

        for node in self._cur_path()["nodes"]:
            if node.is_hovered(pos):
                self.selected_node = node
                node.pop = 0.6
                audio.play("node_select")
                return True

        if self.selected_node and self.buy_rect.collidepoint(pos):
            if self.can_buy(self.selected_node, round_mgr.total_coins):
                round_mgr.total_coins -= self.selected_node.cost
                self.selected_node.bought = True
                self.selected_node.pop = 1.0
                self.last_bought_node_id = self.selected_node.id
                audio.play_upgrade(is_keystone=(self.selected_node.tier == "major"))
                return True
            audio.play_deny()
            return False

        audio.play_click()
        return False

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

    def _draw_page_watermark(self, screen, path):
        cx, cy = 375, 368
        wm = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ink = (*path["ink"], 34)
        ink_soft = (*path["ink"], 20)

        pid = path["id"]
        if pid == "consumption":
            pygame.draw.circle(wm, ink, (cx, cy), 146, 2)
            pygame.draw.circle(wm, ink_soft, (cx, cy), 118, 2)
            pygame.draw.circle(wm, ink_soft, (cx, cy), 84, 1)
            pygame.draw.line(wm, ink, (cx - 140, cy - 38), (cx + 140, cy - 38), 2)
            pygame.draw.line(wm, ink, (cx, cy - 148), (cx, cy + 148), 2)
            pygame.draw.arc(wm, ink, (cx - 156, cy - 38, 60, 74), math.pi, math.tau, 2)
            pygame.draw.arc(wm, ink, (cx + 96, cy - 38, 60, 74), math.pi, math.tau, 2)

        elif pid == "comprehension":
            pygame.draw.circle(wm, ink, (cx, cy), 148, 2)
            pygame.draw.circle(wm, ink_soft, (cx, cy), 104, 2)
            pygame.draw.circle(wm, ink_soft, (cx, cy), 56, 1)
            for deg in range(0, 360, 30):
                rad = math.radians(deg)
                x0 = cx + math.cos(rad) * 138
                y0 = cy + math.sin(rad) * 138
                x1 = cx + math.cos(rad) * 148
                y1 = cy + math.sin(rad) * 148
                pygame.draw.line(wm, ink, (x0, y0), (x1, y1), 2)
            pygame.draw.polygon(wm, ink_soft, [(cx - 118, cy - 132), (cx + 118, cy - 132), (cx, cy)], 2)
            pygame.draw.polygon(wm, ink_soft, [(cx - 118, cy + 132), (cx + 118, cy + 132), (cx, cy)], 2)

        elif pid == "subjugation":
            for deg in (20, 62, 118, 160, 205, 250, 290, 335):
                rad = math.radians(deg)
                x1 = cx + math.cos(rad) * 65
                y1 = cy + math.sin(rad) * 65
                x2 = cx + math.cos(rad + 0.08) * 148
                y2 = cy + math.sin(rad + 0.08) * 148
                pygame.draw.lines(wm, ink, False, [(cx, cy), (x1, y1), (x2, y2)], 2)
            pts = [(cx, cy - 154), (cx + 128, cy), (cx, cy + 154), (cx - 128, cy)]
            pygame.draw.polygon(wm, ink_soft, pts, 2)

        screen.blit(wm, (0, 0))

    def _draw_root_branch(self, screen, p, n, active, path):
        x1, y1 = p.x, p.y
        x2, y2 = n.x, n.y
        accent = path["accent"]

        if n.bought:
            col = accent
            w = 5
        elif active:
            col = (118, 86, 56)
            w = 4
        else:
            col = (182, 154, 118)
            w = 3

        pid = path["id"]

        if pid == "consumption":
            dx = x2 - x1
            mx = (x1 + x2) // 2 + (32 if dx < 0 else (-32 if dx > 0 else 0))
            my = (y1 + y2) // 2 + 16
            pts = []
            steps = 14
            for i in range(steps + 1):
                t = i / steps
                inv = 1.0 - t
                bx = inv * inv * x1 + 2 * inv * t * mx + t * t * x2
                by = inv * inv * y1 + 2 * inv * t * my + t * t * y2
                pts.append((int(bx), int(by)))
            pygame.draw.lines(screen, (62, 42, 26), False, pts, w + 2)
            pygame.draw.lines(screen, col, False, pts, w)
            for idx in (4, 10):
                bx, by = pts[idx]
                pygame.draw.circle(screen, (62, 42, 26), (bx, by), 4)
                pygame.draw.circle(screen, col, (bx, by), 2)

        elif pid == "comprehension":
            mid_y = (y1 + y2) // 2
            pts = [(x1, y1), (x1, mid_y), (x2, mid_y), (x2, y2)]
            pygame.draw.lines(screen, (42, 48, 56), False, pts, w + 2)
            pygame.draw.lines(screen, col, False, pts, w)
            for rx, ry in ((x1, mid_y), (x2, mid_y)):
                pygame.draw.circle(screen, (42, 48, 56), (rx, ry), 4)
                pygame.draw.circle(screen, col, (rx, ry), 2)

        else:
            dx, dy = x2 - x1, y2 - y1
            length = max(1.0, math.hypot(dx, dy))
            px, py = -dy / length, dx / length
            pts = [
                (x1, y1),
                (int(x1 + dx * 0.32 + px * 11), int(y1 + dy * 0.32 + py * 11)),
                (int(x1 + dx * 0.64 - px * 10), int(y1 + dy * 0.64 - py * 10)),
                (x2, y2),
            ]
            pygame.draw.lines(screen, (48, 24, 20), False, pts, w + 2)
            pygame.draw.lines(screen, col, False, pts, w)

    def _poly_regular(self, cx, cy, r, sides, rot_deg=0):
        return [
            (
                cx + math.cos(math.radians(rot_deg + i * 360 / sides)) * r,
                cy + math.sin(math.radians(rot_deg + i * 360 / sides)) * r,
            )
            for i in range(sides)
        ]

    def _draw_node(self, screen, node, path, funds, selected_node, interactive):
        accent = path["accent"]
        pid = path["id"]
        unlocked = self.is_unlocked(node)
        affordable = self.can_buy(node, funds)
        is_sel = (selected_node is node)
        is_hov = interactive and (self.hovered_node is node)

        r = int(node.radius + (node.pop * 5 if interactive else 0))

        if is_sel or is_hov:
            pulse = 3 + int(math.sin(self.time * 6.0) * 2) if is_sel else 2
            pygame.draw.circle(screen, accent, (node.x, node.y), r + pulse + 4, 2)

        if node.bought:
            fill = (52, 36, 26)
            rim = accent
        elif affordable:
            fill = (242, 224, 184)
            rim = accent
        elif unlocked:
            fill = (214, 192, 154)
            rim = (112, 84, 56)
        else:
            fill = (196, 174, 140)
            rim = (146, 122, 92)

        if pid == "consumption":
            pygame.draw.circle(screen, (42, 24, 14), (node.x, node.y), r + 2)
            pygame.draw.circle(screen, fill, (node.x, node.y), r)
            pygame.draw.circle(screen, rim, (node.x, node.y), r, 3)

        elif pid == "comprehension":
            pts_out = self._poly_regular(node.x, node.y, r + 3, 8, 22.5)
            pts_in = self._poly_regular(node.x, node.y, r, 8, 22.5)
            pygame.draw.polygon(screen, (32, 38, 46), pts_out)
            pygame.draw.polygon(screen, fill, pts_in)
            pygame.draw.polygon(screen, rim, pts_in, 3)

        else:
            sides = 4 if node.tier == "major" else 6
            rot = 0 if node.tier == "major" else 30
            pts_out = self._poly_regular(node.x, node.y, r + 3, sides, rot)
            pts_in = self._poly_regular(node.x, node.y, r, sides, rot)
            pygame.draw.polygon(screen, (42, 20, 18), pts_out)
            pygame.draw.polygon(screen, fill, pts_in)
            pygame.draw.polygon(screen, rim, pts_in, 3)

        icon_map = self.node_icons if (unlocked or node.bought) else self.node_icons_locked
        icon = icon_map.get(node.id)
        if icon:
            if node.tier == "major":
                icon = pygame.transform.scale(icon, (28, 28))
            screen.blit(icon, (node.x - icon.get_width() // 2, node.y - icon.get_height() // 2))

    def _draw_spread_contents(self, screen, path_idx, round_mgr, selected_node, interactive=True):
        path = self.pathways[path_idx]
        accent = path["accent"]
        ink = path["ink"]

        self._draw_page_watermark(screen, path)

        lp_title = self.title_font.render(f"PATH OF {path['name']}", True, ink)
        screen.blit(lp_title, (375 - lp_title.get_width() // 2, 134))
        pygame.draw.line(screen, (168, 136, 98), (186, 166), (564, 166), 2)

        for node in path["nodes"]:
            for pid in node.parents:
                parent_node = self.all_nodes[pid]
                self._draw_root_branch(screen, parent_node, node, self.is_unlocked(node), path)

        for node in path["nodes"]:
            self._draw_node(screen, node, path, round_mgr.total_coins, selected_node, interactive)

        p_left = self.small_font.render(f"- {path['pages'][0]} -", True, (132, 102, 72))
        screen.blit(p_left, (375 - p_left.get_width() // 2, 566))

        rp_x = 716
        rp_w = 376

        lore_hdr = self.title_font.render("CHRONICLE", True, ink)
        screen.blit(lore_hdr, (904 - lore_hdr.get_width() // 2, 134))
        pygame.draw.line(screen, (168, 136, 98), (716, 166), (1092, 166), 2)

        y = 180
        for line in self._wrap_text(self.body_font, path["lore"], rp_w):
            surf = self.body_font.render(line, True, (62, 42, 28))
            screen.blit(surf, (rp_x, y))
            y += 22

        div_y = 312
        pygame.draw.line(screen, (168, 136, 98), (716, div_y), (1092, div_y), 2)

        if selected_node:
            n = selected_node
            tier_lbl = "KEYSTONE" if n.tier == "major" else ("ROOT" if n.tier == "root" else "MINOR")

            icon = self.node_icons.get(n.id)
            title_x = rp_x
            if icon:
                ibadge = pygame.Rect(rp_x, div_y + 12, 34, 34)
                pygame.draw.rect(screen, (42, 26, 18), ibadge, border_radius=4)
                pygame.draw.rect(screen, accent, ibadge, width=2, border_radius=4)
                screen.blit(icon, (ibadge.centerx - icon.get_width() // 2, ibadge.centery - icon.get_height() // 2))
                title_x = rp_x + 44

            n_title = self.title_font.render(n.name, True, ink)
            n_tier = self.small_font.render(f"[{tier_lbl}]", True, accent)
            screen.blit(n_title, (title_x, div_y + 16))
            screen.blit(n_tier, (1092 - n_tier.get_width(), div_y + 22))

            eff_surf = self.sub_font.render(n.desc, True, (42, 26, 16))
            screen.blit(eff_surf, (rp_x, div_y + 56))

            py = div_y + 88
            for line in self._wrap_text(self.poem_font, n.poem, rp_w):
                psurf = self.poem_font.render(line, True, (112, 74, 46))
                screen.blit(psurf, (rp_x, py))
                py += 20

            unlocked = self.is_unlocked(n)
            affordable = self.can_buy(n, round_mgr.total_coins)

            if n.bought:
                btn_bg = (86, 118, 74)
                btn_border = (46, 68, 38)
                btn_txt = "INSCRIBED"
                txt_col = (242, 248, 232)
            elif not unlocked:
                btn_bg = (146, 126, 102)
                btn_border = (98, 80, 60)
                btn_txt = "LOCKED  (INSCRIBE PRIOR ROOT)"
                txt_col = (72, 54, 38)
            elif affordable:
                hov = interactive and self.hovered_buy
                btn_bg = accent if not hov else (min(255, accent[0] + 22), min(255, accent[1] + 22), min(255, accent[2] + 22))
                btn_border = (42, 24, 14)
                btn_txt = f"INSCRIBE  -  {n.cost}g"
                txt_col = (255, 248, 228)
            else:
                btn_bg = (132, 86, 76)
                btn_border = (78, 42, 36)
                btn_txt = f"NEED {n.cost}g"
                txt_col = (246, 224, 214)

            pygame.draw.rect(screen, (36, 22, 14), self.buy_rect.inflate(4, 4), border_radius=4)
            pygame.draw.rect(screen, btn_bg, self.buy_rect, border_radius=3)
            pygame.draw.rect(screen, btn_border, self.buy_rect, width=2, border_radius=3)
            b_surf = self.btn_font.render(btn_txt, True, txt_col)
            screen.blit(b_surf, (self.buy_rect.centerx - b_surf.get_width() // 2, self.buy_rect.centery - b_surf.get_height() // 2))
        else:
            hint_lines = [
                "Select a root on the left page",
                "to read its inscription and",
                "carve it into your path.",
            ]
            hy = div_y + 52
            for line in hint_lines:
                hs = self.body_font.render(line, True, (124, 96, 68))
                screen.blit(hs, (904 - hs.get_width() // 2, hy))
                hy += 24

        p_right = self.small_font.render(f"- {path['pages'][1]} -", True, (132, 102, 72))
        screen.blit(p_right, (904 - p_right.get_width() // 2, 566))

    def _draw_realistic_flip(self, screen):
        t = max(0.0, min(1.0, self.flip_t))
        eased = t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
        angle = eased * math.pi

        if self.flip_dir == 1:
            screen.blit(self.flip_from_left, self.left_page_rect.topleft)
            screen.blit(self.flip_to_right, self.right_page_rect.topleft)
            turning_surf = self.flip_from_right if eased < 0.5 else self.flip_to_left
            on_right = eased < 0.5
        else:
            screen.blit(self.flip_to_left, self.left_page_rect.topleft)
            screen.blit(self.flip_from_right, self.right_page_rect.topleft)
            turning_surf = self.flip_from_left if eased < 0.5 else self.flip_to_right
            on_right = eased >= 0.5

        sin_a = math.sin(angle)
        cos_a = abs(math.cos(angle))

        shad_w = max(8, int(self.page_w * (0.14 + 0.42 * sin_a)))
        shad_surf = pygame.Surface((shad_w, self.page_h), pygame.SRCALPHA)
        for sx in range(shad_w):
            frac = sx / max(1, shad_w - 1)
            falloff = (1.0 - frac) ** 1.8 if on_right else (frac ** 1.8)
            alpha = int(125 * sin_a * falloff)
            if alpha > 0:
                pygame.draw.line(shad_surf, (22, 14, 10, alpha), (sx, 0), (sx, self.page_h))
        shad_x = self.spine_x if on_right else (self.spine_x - shad_w)
        screen.blit(shad_surf, (shad_x, self.page_top))

        strips = 28
        src_sw = self.page_w / strips
        proj_w = max(2.0, self.page_w * cos_a)
        dst_sw = proj_w / strips

        for i in range(strips):
            if on_right:
                u = (i + 0.5) / strips
                src_x = int(i * src_sw)
                dst_x = self.spine_x + i * dst_sw
            else:
                u = 1.0 - (i + 0.5) / strips
                src_x = int(i * src_sw)
                dst_x = self.spine_x - proj_w + i * dst_sw

            sw_src = max(1, int(math.ceil(src_sw)))
            if src_x + sw_src > self.page_w:
                sw_src = self.page_w - src_x
            if sw_src <= 0:
                continue

            curl = math.sin(u * math.pi * 0.78) * sin_a
            top_lift = int(curl * 34.0 + u * sin_a * 12.0)
            bot_lift = int(curl * 16.0 + u * sin_a * 6.0)
            strip_h = max(16, self.page_h + (top_lift - bot_lift))
            strip_w = max(1, int(math.ceil(dst_sw)) + 1)

            raw_strip = turning_surf.subsurface((src_x, 0, sw_src, self.page_h))
            scaled_strip = pygame.transform.smoothscale(raw_strip, (strip_w, strip_h))

            shade_alpha = int((1.0 - cos_a) * 85 * (1.0 - u * 0.45) + (1.0 - u) * 32 * sin_a)
            if shade_alpha > 4:
                dark = pygame.Surface((strip_w, strip_h), pygame.SRCALPHA)
                dark.fill((26, 16, 10, min(145, shade_alpha)))
                scaled_strip.blit(dark, (0, 0))

            crest = max(0.0, 1.0 - abs(u - 0.58) * 3.2) * sin_a
            if crest > 0.08:
                hi = pygame.Surface((strip_w, strip_h), pygame.SRCALPHA)
                hi.fill((255, 244, 214, int(crest * 42)))
                scaled_strip.blit(hi, (0, 0))

            screen.blit(scaled_strip, (int(dst_x), self.page_top - top_lift))

        edge_x = int(self.spine_x + proj_w) if on_right else int(self.spine_x - proj_w)
        edge_curl = math.sin(0.78 * math.pi) * sin_a
        edge_top = self.page_top - int(edge_curl * 34.0 + sin_a * 12.0)
        edge_bot = edge_top + max(16, self.page_h + int((edge_curl * 34.0 + sin_a * 12.0) - (edge_curl * 16.0 + sin_a * 6.0)))
        pygame.draw.line(screen, (96, 68, 42), (edge_x, edge_top), (edge_x, edge_bot), 2)

    def _draw_pouch_badge(self, screen, round_mgr):
        gold_surf = self.hud_font.render(f"{round_mgr.total_coins}g", True, GOLD_COLOR)
        w = max(112, 12 + self.icon_pouch.get_width() + 10 + gold_surf.get_width() + 16)
        rect = pygame.Rect(WIDTH - w - 20, 18, w, 40)

        pygame.draw.rect(screen, (14, 10, 10), rect.inflate(4, 4), border_radius=6)
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(surf, (38, 26, 20, 225), (0, 0, rect.w, rect.h), border_radius=5)
        pygame.draw.line(surf, (96, 70, 50, 160), (4, 3), (rect.w - 5, 3), 2)
        screen.blit(surf, rect.topleft)
        pygame.draw.rect(screen, (204, 162, 82), rect, width=2, border_radius=5)

        screen.blit(self.icon_pouch, (rect.x + 10, rect.centery - self.icon_pouch.get_height() // 2))
        screen.blit(gold_surf, (rect.right - gold_surf.get_width() - 16, rect.centery - gold_surf.get_height() // 2 + 1))

    def draw(self, screen, round_mgr):
        backdrop = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        backdrop.fill((16, 11, 10, 215))
        screen.blit(backdrop, (0, 0))

        screen.blit(self.spread_img, (0, 0))
        self._draw_pouch_badge(screen, round_mgr)

        if self.flip_active:
            self._draw_realistic_flip(screen)
        else:
            self._draw_spread_contents(screen, self.active_path, round_mgr, self.selected_node, interactive=True)

            for rect, sym, d in ((self.prev_page_rect, "<", -1), (self.next_page_rect, ">", 1)):
                hov = (self.hovered_arrow == d)
                bg = (96, 64, 42) if hov else (62, 42, 28)
                border = GOLD_COLOR if hov else (168, 134, 86)
                pygame.draw.rect(screen, (20, 14, 14), rect.inflate(4, 4), border_radius=4)
                pygame.draw.rect(screen, bg, rect, border_radius=3)
                pygame.draw.rect(screen, border, rect, width=2, border_radius=3)
                s = self.sub_font.render(sym, True, (255, 244, 214) if hov else (242, 224, 188))
                screen.blit(s, (rect.centerx - s.get_width() // 2, rect.centery - s.get_height() // 2))