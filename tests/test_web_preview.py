import json
import os
import sys
import unittest
import urllib.request

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pygame
from web_preview import (
    WebPreviewBridge,
    clamp_game_pos,
    resolve_pygame_key,
    should_use_web_preview,
)


class WebPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_mode_detection(self):
        self.assertTrue(should_use_web_preview({"PORT": "3000"}, platform="linux"))
        self.assertFalse(should_use_web_preview({"PORT": "3000", "DISPLAY": ":0"}, platform="linux"))
        self.assertFalse(should_use_web_preview({}, platform="linux"))
        self.assertFalse(should_use_web_preview({"PORT": "3000"}, platform="win32"))
        self.assertTrue(should_use_web_preview({"WEB_PREVIEW": "1"}, platform="win32"))
        self.assertFalse(should_use_web_preview({"PORT": "3000", "WEB_PREVIEW": "0"}, platform="linux"))

    def test_coordinate_clamping_and_key_mapping(self):
        self.assertEqual(clamp_game_pos(-50, 9000), (0, 719))
        self.assertEqual(clamp_game_pos(640.4, 360.6), (640, 361))
        self.assertEqual(resolve_pygame_key(pygame, "Space", " "), pygame.K_SPACE)
        self.assertEqual(resolve_pygame_key(pygame, "Escape", "Escape"), pygame.K_ESCAPE)
        self.assertEqual(resolve_pygame_key(pygame, "KeyM", "m"), pygame.K_m)
        self.assertEqual(resolve_pygame_key(pygame, "Tab", "Tab"), pygame.K_TAB)

    def test_http_bridge_serves_html_frame_and_inputs(self):
        bridge = WebPreviewBridge(1280, 720)
        bridge.start(host="127.0.0.1", port=0)
        try:
            port = bridge.server.server_address[1]
            self.screen.fill((48, 22, 28))
            bridge.publish_frame(pygame, self.screen)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(json.loads(resp.read().decode("utf-8")), {"ok": True})

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("Hands of Virtue", html)
                self.assertIn('id="game"', html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/frame.jpg", timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                jpeg = resp.read()
                self.assertTrue(jpeg.startswith(b"\xff\xd8"))

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/input",
                data=json.dumps({"type": "mousedown", "x": 512, "y": 420, "button": 1}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                self.assertEqual(resp.status, 200)

            pygame.event.clear()
            bridge.pump_events(pygame)
            self.assertEqual(bridge.get_mouse_pos(pygame), (512, 420))
            self.assertEqual(bridge.get_mouse_pressed(pygame)[0], True)
            events = pygame.event.get()
            self.assertTrue(any(e.type == pygame.MOUSEBUTTONDOWN and e.pos == (512, 420) for e in events))
        finally:
            bridge.stop()


if __name__ == "__main__":
    unittest.main()
