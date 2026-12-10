"""Unit tests for economy scaling, bill urgency, and Guild Tome progression balance."""

import math
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from round_manager import RoundManager
from settings import (
    BASE_BILL,
    BASE_COMBO_DURATION,
    BASE_HP,
    BASE_REWARD,
    COMBO_MULT_CAP,
    COMBO_MULT_STEP,
    HP_SCALE,
    REWARD_SCALE,
    ROUND_DURATION,
)
from skill_tree import build_skill_pathways


class TestEconomyAndScaling(unittest.TestCase):
    def test_combo_multiplier_is_bounded_and_clean(self):
        rm = RoundManager()
        self.assertAlmostEqual(rm.combo_duration, BASE_COMBO_DURATION, places=4)
        self.assertEqual(rm.get_multiplier(), 1.0)

        rm.register_kill()  # combo = 1
        self.assertEqual(rm.get_multiplier(), 1.0)

        rm.register_kill()  # combo = 2
        self.assertAlmostEqual(rm.get_multiplier(), 1.0 + COMBO_MULT_STEP, places=4)

        for _ in range(30):
            rm.register_kill()
        self.assertAlmostEqual(rm.get_multiplier(), COMBO_MULT_CAP, places=4)
        self.assertLessEqual(rm.get_multiplier(), 2.5)

    def test_bill_escalation_outpaces_base_rewards_and_accelerates_late(self):
        rm = RoundManager()
        bills = []
        for day in range(1, 13):
            rm.round_number = day
            bills.append(rm.calculate_bill())

        self.assertEqual(bills[0], BASE_BILL)
        for i in range(1, len(bills)):
            self.assertGreater(bills[i], bills[i - 1])

        # Late-game (Day 7+) growth rate should exceed early-game growth rate
        early_ratio = bills[2] / bills[1]
        late_ratio = bills[8] / bills[7]
        self.assertGreater(late_ratio, early_ratio)

        # Day 10 bill must create real endgame pressure (> 1000g)
        self.assertGreater(bills[9], 1000)

    def test_skill_tree_pricing_and_power_ceilings(self):
        pathways = build_skill_pathways()
        all_nodes = {}
        for path in pathways:
            for node in path["nodes"]:
                self.assertNotIn(node.id, all_nodes)
                all_nodes[node.id] = node

        self.assertEqual(len(all_nodes), 27)

        # Every node has valid parents and costs strictly more than each direct parent
        for node in all_nodes.values():
            for pid in node.parents:
                self.assertIn(pid, all_nodes)
                self.assertGreater(
                    node.cost,
                    all_nodes[pid].cost,
                    f"{node.id} ({node.cost}) should cost more than parent {pid} ({all_nodes[pid].cost})",
                )

        # Root nodes should cost roughly a full Day 1 surplus (~40-60g), keystones much higher (>= 600g)
        roots = [n for n in all_nodes.values() if n.tier == "root"]
        majors = [n for n in all_nodes.values() if n.tier == "major"]
        self.assertEqual(len(roots), 3)
        self.assertGreaterEqual(len(majors), 5)
        for r in roots:
            self.assertGreaterEqual(r.cost, 40)
            self.assertLessEqual(r.cost, 60)
        for m in majors:
            self.assertGreaterEqual(m.cost, 600)

        # Cumulative stat ceilings prevent runaway economy/duration exploits
        total_coin_bonus = sum(n.stats.get("coin_mult", 0.0) for n in all_nodes.values())
        total_extra_time = sum(n.stats.get("time", 0.0) for n in all_nodes.values())
        total_rapid = sum(n.stats.get("rapid_rate", 0.0) for n in all_nodes.values())
        self.assertLessEqual(1.0 + total_coin_bonus, 2.15)
        self.assertLessEqual(total_extra_time, 15.0)
        self.assertLessEqual(total_rapid, 8.5)

    def test_unupgraded_player_cannot_ignore_upgrades_and_day1_is_paced(self):
        rm = RoundManager()
        # Simulate Day 1 with 15 kills at steady combo
        earned_day1 = 0
        for _ in range(15):
            rm.register_kill()
            earned_day1 += max(1, int(round(BASE_REWARD * rm.get_multiplier())))

        surplus_day1 = earned_day1 - rm.bill
        self.assertGreater(surplus_day1, 0, "Active Day 1 player should cover the bill")

        # Day 1 surplus should allow at most 1-2 starter root nodes, never 3+
        pathways = build_skill_pathways()
        root_costs = sorted(
            n.cost for p in pathways for n in p["nodes"] if n.tier == "root"
        )
        self.assertLess(surplus_day1, sum(root_costs[:2]), "Day 1 surplus should afford 1 root node, not multiple")

        # Unupgraded player (2 base dmg, 4.2 clicks/s @ 80% accuracy) must fail by Day 4
        bank = 0
        failed_day = None
        for day in range(1, 7):
            rm.round_number = day
            hp = max(1, int(round(BASE_HP * (HP_SCALE ** (day - 1)))))
            rew = max(1, int(round(BASE_REWARD * (REWARD_SCALE ** (day - 1)))))
            bill = rm.calculate_bill()
            ttk = math.ceil(hp / 2.0) / (4.2 * 0.80) + 0.48
            kills = int(ROUND_DURATION / ttk)
            rm.reset_combo()
            earned = 0
            for k in range(kills):
                if k == 0 or ttk <= BASE_COMBO_DURATION * 0.92:
                    rm.register_kill()
                else:
                    rm.combo = 1
                earned += max(1, int(round(rew * rm.get_multiplier())))
            if bank + earned < bill:
                failed_day = day
                break
            bank = bank + earned - bill

        self.assertIsNotNone(failed_day)
        self.assertLessEqual(failed_day, 4, "Unupgraded player should lose to rising bills by Day 4")


if __name__ == "__main__":
    unittest.main()
