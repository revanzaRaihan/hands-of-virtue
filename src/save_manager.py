"""Persistent run progress save/load manager for Hands of Virtue."""

import json
import os

from skill_tree import build_skill_pathways

SAVE_PROGRESS_PATH = os.path.join(os.path.dirname(__file__), "..", "save_progress.json")
SAVE_VERSION = 1
VALID_PHASES = ("DAY_START", "GUILD")


def _valid_node_ids():
    ids = set()
    for path in build_skill_pathways():
        for node in path["nodes"]:
            ids.add(node.id)
    return ids


class SaveManager:
    """Validates, persists, loads, and clears run progress on disk."""

    def __init__(self, path=SAVE_PROGRESS_PATH):
        self.path = path
        self._valid_nodes = _valid_node_ids()

    def has_save(self):
        return self.load() is not None

    def get_summary(self):
        data = self.load()
        if data is None:
            return None
        return {
            "round_number": data["round_number"],
            "total_coins": data["total_coins"],
            "phase": data["phase"],
            "upgrades": len(data["bought_nodes"]),
        }

    def sanitize(self, raw):
        if not isinstance(raw, dict):
            return None
        try:
            round_number = int(raw.get("round_number", 0))
            total_coins = int(raw.get("total_coins", 0))
        except (TypeError, ValueError):
            return None
        if round_number < 1 or total_coins < 0:
            return None

        phase = raw.get("phase", "DAY_START")
        if phase not in VALID_PHASES:
            phase = "DAY_START"

        raw_nodes = raw.get("bought_nodes", [])
        if not isinstance(raw_nodes, list):
            raw_nodes = []
        bought_nodes = sorted({str(nid) for nid in raw_nodes if str(nid) in self._valid_nodes})

        return {
            "version": SAVE_VERSION,
            "round_number": round_number,
            "total_coins": total_coins,
            "bought_nodes": bought_nodes,
            "phase": phase,
        }

    def save_state(self, round_number, total_coins, bought_nodes, phase="DAY_START"):
        if not self.path:
            return False
        payload = self.sanitize(
            {
                "version": SAVE_VERSION,
                "round_number": round_number,
                "total_coins": total_coins,
                "bought_nodes": list(bought_nodes or []),
                "phase": phase,
            }
        )
        if payload is None:
            return False
        try:
            tmp_path = f"{self.path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            os.replace(tmp_path, self.path)
            return True
        except Exception:
            try:
                with open(self.path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                return True
            except Exception:
                return False

    def load(self):
        if not self.path or not os.path.exists(self.path):
            return None
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            return None
        return self.sanitize(raw)

    def clear(self):
        if not self.path:
            return False
        try:
            if os.path.exists(self.path):
                os.remove(self.path)
            return True
        except Exception:
            return False
