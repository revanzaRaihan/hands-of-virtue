import http.server
import io
import json
import os
import sys
import threading
import time


GAME_WIDTH = 1280
GAME_HEIGHT = 720
TARGET_WEB_FPS = 30


KEY_MAP_NAMES = {
    "Escape": "K_ESCAPE",
    "Space": "K_SPACE",
    " ": "K_SPACE",
    "Enter": "K_RETURN",
    "Return": "K_RETURN",
    "Tab": "K_TAB",
    "Backspace": "K_BACKSPACE",
    "ArrowUp": "K_UP",
    "ArrowDown": "K_DOWN",
    "ArrowLeft": "K_LEFT",
    "ArrowRight": "K_RIGHT",
    "Minus": "K_MINUS",
    "-": "K_MINUS",
    "Equal": "K_EQUALS",
    "=": "K_EQUALS",
    "BracketLeft": "K_LEFTBRACKET",
    "[": "K_LEFTBRACKET",
    "BracketRight": "K_RIGHTBRACKET",
    "]": "K_RIGHTBRACKET",
}


def should_use_web_preview(env=None, platform=None):
    """Enable headless HTTP preview only when running under a server PORT without a desktop display."""
    env_map = os.environ if env is None else env
    plat = sys.platform if platform is None else platform
    flag = env_map.get("WEB_PREVIEW", "").strip().lower()
    if flag in ("1", "true", "yes"):
        return True
    if flag in ("0", "false", "no"):
        return False
    has_port = bool(env_map.get("PORT", "").strip())
    has_display = bool(env_map.get("DISPLAY") or env_map.get("WAYLAND_DISPLAY"))
    return has_port and plat.startswith("linux") and not has_display


def clamp_game_pos(x, y, width=GAME_WIDTH, height=GAME_HEIGHT):
    try:
        gx = int(round(float(x)))
        gy = int(round(float(y)))
    except (TypeError, ValueError):
        return (width // 2, height // 2)
    return (max(0, min(width - 1, gx)), max(0, min(height - 1, gy)))


def resolve_pygame_key(pygame_mod, code="", key=""):
    """Map a browser KeyboardEvent code/key pair to a pygame key constant."""
    for candidate in (code, key):
        if not candidate:
            continue
        attr = KEY_MAP_NAMES.get(candidate)
        if attr and hasattr(pygame_mod, attr):
            return getattr(pygame_mod, attr)
    if code and code.startswith("Key") and len(code) == 4:
        ch = code[3].lower()
        attr = f"K_{ch}"
        if hasattr(pygame_mod, attr):
            return getattr(pygame_mod, attr)
    if code and code.startswith("Digit") and len(code) == 6:
        attr = f"K_{code[5]}"
        if hasattr(pygame_mod, attr):
            return getattr(pygame_mod, attr)
    if key and len(key) == 1:
        ch = key.lower()
        attr = f"K_{ch}"
        if hasattr(pygame_mod, attr):
            return getattr(pygame_mod, attr)
    return None


def _build_index_html(width=GAME_WIDTH, height=GAME_HEIGHT):
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hands of Virtue</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: #070607;
      display: flex;
      align-items: center;
      justify-content: center;
      user-select: none;
      -webkit-user-select: none;
    }}
    #stage {{
      position: relative;
      width: 100vw;
      height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    #game {{
      display: block;
      width: min(100vw, calc(100vh * {width} / {height}));
      height: min(100vh, calc(100vw * {height} / {width}));
      image-rendering: pixelated;
      image-rendering: crisp-edges;
      cursor: none;
      background: #0b090a;
      box-shadow: 0 0 60px rgba(0, 0, 0, 0.85);
      outline: none;
    }}
  </style>
</head>
<body>
  <main id="stage">
    <canvas id="game" width="{width}" height="{height}" tabindex="0" aria-label="Hands of Virtue game canvas"></canvas>
  </main>
  <script>
    (() => {{
      const W = {width};
      const H = {height};
      const canvas = document.getElementById("game");
      const ctx = canvas.getContext("2d", {{ alpha: false }});
      ctx.imageSmoothingEnabled = false;
      canvas.focus();

      let lastSeq = "";
      let running = true;
      let moveQueued = null;
      let moveTimer = null;

      function toGameCoords(e) {{
        const rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return {{ x: W >> 1, y: H >> 1 }};
        const x = Math.max(0, Math.min(W - 1, Math.round(((e.clientX - rect.left) / rect.width) * W)));
        const y = Math.max(0, Math.min(H - 1, Math.round(((e.clientY - rect.top) / rect.height) * H)));
        return {{ x, y }};
      }}

      function sendInput(payload) {{
        fetch("/input", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify(payload),
          keepalive: true,
        }}).catch(() => {{}});
      }}

      function flushMove() {{
        moveTimer = null;
        if (moveQueued) {{
          const pos = moveQueued;
          moveQueued = null;
          sendInput({{ type: "mousemove", x: pos.x, y: pos.y }});
        }}
      }}

      canvas.addEventListener("mousemove", (e) => {{
        moveQueued = toGameCoords(e);
        if (!moveTimer) {{
          moveTimer = setTimeout(flushMove, 28);
        }}
      }});

      canvas.addEventListener("mousedown", (e) => {{
        e.preventDefault();
        canvas.focus();
        const pos = toGameCoords(e);
        moveQueued = null;
        sendInput({{ type: "mousedown", x: pos.x, y: pos.y, button: e.button + 1 }});
      }});

      window.addEventListener("mouseup", (e) => {{
        const pos = toGameCoords(e);
        sendInput({{ type: "mouseup", x: pos.x, y: pos.y, button: e.button + 1 }});
      }});

      canvas.addEventListener("contextmenu", (e) => e.preventDefault());

      canvas.addEventListener("wheel", (e) => {{
        e.preventDefault();
        const dy = e.deltaY < 0 ? 1 : (e.deltaY > 0 ? -1 : 0);
        const dx = e.deltaX < 0 ? 1 : (e.deltaX > 0 ? -1 : 0);
        sendInput({{ type: "wheel", dx, dy }});
      }}, {{ passive: false }});

      window.addEventListener("keydown", (e) => {{
        if (["Space", "Tab", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.code)) {{
          e.preventDefault();
        }}
        if (e.repeat) return;
        sendInput({{ type: "keydown", code: e.code, key: e.key }});
      }});

      window.addEventListener("keyup", (e) => {{
        sendInput({{ type: "keyup", code: e.code, key: e.key }});
      }});

      async function pollFrame() {{
        while (running) {{
          const t0 = performance.now();
          try {{
            const headers = lastSeq ? {{ "If-None-Match": lastSeq }} : {{}};
            const resp = await fetch("/frame.jpg", {{ cache: "no-store", headers }});
            if (resp.status === 200) {{
              const etag = resp.headers.get("ETag");
              if (etag) lastSeq = etag;
              const blob = await resp.blob();
              const bmp = await createImageBitmap(blob);
              ctx.drawImage(bmp, 0, 0, W, H);
              bmp.close();
            }}
          }} catch (_) {{
            await new Promise((r) => setTimeout(r, 120));
          }}
          const elapsed = performance.now() - t0;
          const waitMs = Math.max(8, 33 - elapsed);
          await new Promise((r) => setTimeout(r, waitMs));
        }}
      }}

      pollFrame();
    }})();
  </script>
</body>
</html>"""


class _ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class WebPreviewBridge:
    """Streams Pygame frames over HTTP and feeds browser input back into Pygame."""

    def __init__(self, width=GAME_WIDTH, height=GAME_HEIGHT):
        self.width = width
        self.height = height
        self.active = False
        self.server = None
        self.thread = None
        self._lock = threading.Lock()
        self._frame_ready = threading.Event()
        self._latest_jpeg = b""
        self._frame_seq = 0
        self._last_encode_ts = 0.0
        self._mouse_pos = (width // 2, height // 2)
        self._mouse_buttons = [False, False, False]
        self._pending_inputs = []
        self._html_bytes = _build_index_html(width, height).encode("utf-8")

    def configure_headless_env(self):
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    def start(self, host=None, port=None):
        if self.active:
            return
        bind_host = host or os.environ.get("HOST", "0.0.0.0")
        bind_port = int(port if port is not None else os.environ.get("PORT", "3000"))
        bridge = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format, *args):
                pass

            def _send_bytes(self, status, content_type, data, extra_headers=None, head_only=False):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                if extra_headers:
                    for k, v in extra_headers.items():
                        self.send_header(k, v)
                self.end_headers()
                if not head_only and data:
                    try:
                        self.wfile.write(data)
                    except (BrokenPipeError, ConnectionResetError):
                        pass

            def do_HEAD(self):
                path = self.path.split("?", 1)[0]
                if path in ("/", "/index.html"):
                    self._send_bytes(200, "text/html; charset=utf-8", bridge._html_bytes, head_only=True)
                elif path == "/health":
                    self._send_bytes(200, "application/json", b'{"ok":true}', head_only=True)
                else:
                    self._send_bytes(404, "text/plain", b"Not Found", head_only=True)

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path in ("/", "/index.html"):
                    self._send_bytes(200, "text/html; charset=utf-8", bridge._html_bytes)
                    return
                if path == "/health":
                    self._send_bytes(200, "application/json", b'{"ok":true}')
                    return
                if path == "/frame.jpg":
                    if not bridge._frame_ready.is_set():
                        bridge._frame_ready.wait(timeout=2.0)
                    with bridge._lock:
                        jpeg = bridge._latest_jpeg
                        seq = bridge._frame_seq
                    if not jpeg:
                        self._send_bytes(204, "text/plain", b"")
                        return
                    etag = f'"{seq}"'
                    if self.headers.get("If-None-Match") == etag:
                        self.send_response(304)
                        self.send_header("ETag", etag)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    self._send_bytes(200, "image/jpeg", jpeg, extra_headers={"ETag": etag})
                    return
                if path == "/favicon.ico":
                    self._send_bytes(204, "image/x-icon", b"")
                    return
                self._send_bytes(404, "text/plain", b"Not Found")

            def do_POST(self):
                path = self.path.split("?", 1)[0]
                if path != "/input":
                    self._send_bytes(404, "text/plain", b"Not Found")
                    return
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length <= 0 or length > 8192:
                    self._send_bytes(400, "application/json", b'{"ok":false}')
                    return
                try:
                    raw = self.rfile.read(length)
                    payload = json.loads(raw.decode("utf-8"))
                except Exception:
                    self._send_bytes(400, "application/json", b'{"ok":false}')
                    return
                if isinstance(payload, dict):
                    bridge.enqueue_input(payload)
                self._send_bytes(200, "application/json", b'{"ok":true}')

        self.server = _ReusableThreadingHTTPServer((bind_host, bind_port), Handler)
        self.active = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        if self.server is not None:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
            self.server = None
        self.active = False

    def enqueue_input(self, payload):
        evt_type = payload.get("type")
        with self._lock:
            if evt_type in ("mousemove", "mousedown", "mouseup"):
                pos = clamp_game_pos(payload.get("x"), payload.get("y"), self.width, self.height)
                self._mouse_pos = pos
                if evt_type == "mousedown":
                    btn = int(payload.get("button", 1))
                    if 1 <= btn <= 3:
                        self._mouse_buttons[btn - 1] = True
                elif evt_type == "mouseup":
                    btn = int(payload.get("button", 1))
                    if 1 <= btn <= 3:
                        self._mouse_buttons[btn - 1] = False
                payload = dict(payload)
                payload["x"], payload["y"] = pos
            if len(self._pending_inputs) < 256:
                self._pending_inputs.append(payload)

    def pump_events(self, pygame_mod):
        if not self.active:
            return
        with self._lock:
            queued = self._pending_inputs
            self._pending_inputs = []
            cur_pos = self._mouse_pos
            cur_buttons = tuple(self._mouse_buttons)

        for item in queued:
            evt_type = item.get("type")
            if evt_type == "mousemove":
                pos = (item["x"], item["y"])
                pygame_mod.event.post(
                    pygame_mod.event.Event(
                        pygame_mod.MOUSEMOTION,
                        {"pos": pos, "rel": (0, 0), "buttons": cur_buttons},
                    )
                )
            elif evt_type == "mousedown":
                pos = (item["x"], item["y"])
                btn = int(item.get("button", 1))
                pygame_mod.event.post(
                    pygame_mod.event.Event(
                        pygame_mod.MOUSEBUTTONDOWN,
                        {"pos": pos, "button": btn},
                    )
                )
            elif evt_type == "mouseup":
                pos = (item["x"], item["y"])
                btn = int(item.get("button", 1))
                pygame_mod.event.post(
                    pygame_mod.event.Event(
                        pygame_mod.MOUSEBUTTONUP,
                        {"pos": pos, "button": btn},
                    )
                )
            elif evt_type == "wheel":
                dx = int(item.get("dx", 0))
                dy = int(item.get("dy", 0))
                pygame_mod.event.post(
                    pygame_mod.event.Event(
                        pygame_mod.MOUSEWHEEL,
                        {"x": dx, "y": dy, "flipped": False},
                    )
                )
            elif evt_type in ("keydown", "keyup"):
                key_const = resolve_pygame_key(pygame_mod, item.get("code", ""), item.get("key", ""))
                if key_const is not None:
                    pg_type = pygame_mod.KEYDOWN if evt_type == "keydown" else pygame_mod.KEYUP
                    pygame_mod.event.post(
                        pygame_mod.event.Event(
                            pg_type,
                            {"key": key_const, "mod": 0, "unicode": item.get("key", "")},
                        )
                    )
        try:
            pygame_mod.mouse.set_pos(cur_pos)
        except Exception:
            pass

    def get_mouse_pos(self, pygame_mod):
        if not self.active:
            return pygame_mod.mouse.get_pos()
        with self._lock:
            return self._mouse_pos

    def get_mouse_pressed(self, pygame_mod):
        if not self.active:
            return pygame_mod.mouse.get_pressed()
        with self._lock:
            return tuple(self._mouse_buttons)

    def publish_frame(self, pygame_mod, surface):
        if not self.active:
            return
        now = time.monotonic()
        if self._frame_seq > 0 and (now - self._last_encode_ts) < (1.0 / TARGET_WEB_FPS):
            return
        buf = io.BytesIO()
        pygame_mod.image.save(surface, buf, "frame.jpg")
        data = buf.getvalue()
        with self._lock:
            self._latest_jpeg = data
            self._frame_seq += 1
            self._last_encode_ts = now
        self._frame_ready.set()
