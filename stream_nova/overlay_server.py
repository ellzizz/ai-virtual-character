"""
overlay_server.py - Web server lokal untuk OBS Browser Source overlay
Buka di OBS: Browser Source → http://localhost:7860
"""
import threading
import json
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional

# State global overlay
_state = {
    "character": "Nova",
    "message":   "",
    "username":  "",
    "platform":  "",
    "typing":    False,
    "timestamp": 0,
}
_state_lock = threading.Lock()

HTML_OVERLAY = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    background: transparent;
    font-family: 'Segoe UI', sans-serif;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    height: 100vh;
    padding: 20px;
  }

  #container {
    max-width: 680px;
  }

  /* Chat bubble dari viewer */
  #viewer-bubble {
    display: none;
    background: rgba(30, 30, 50, 0.85);
    border-left: 3px solid #7c83fd;
    border-radius: 8px;
    padding: 8px 14px;
    margin-bottom: 10px;
    animation: fadeIn 0.3s ease;
  }

  #viewer-name {
    font-size: 12px;
    color: #7c83fd;
    font-weight: bold;
    margin-bottom: 2px;
  }

  #viewer-msg {
    font-size: 14px;
    color: #ddd;
  }

  /* Platform badge */
  .badge {
    display: inline-block;
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 4px;
    margin-left: 6px;
    vertical-align: middle;
  }
  .badge-youtube { background: #ff0000; color: white; }
  .badge-tiktok  { background: #010101; color: white; border: 1px solid #69c9d0; }
  .badge-twitch  { background: #9146ff; color: white; }
  .badge-local   { background: #555; color: white; }

  /* Nova bubble */
  #nova-bubble {
    display: none;
    background: rgba(20, 20, 40, 0.92);
    border: 1px solid rgba(124, 131, 253, 0.4);
    border-radius: 12px;
    padding: 14px 18px;
    animation: slideUp 0.4s ease;
    backdrop-filter: blur(8px);
  }

  #nova-header {
    display: flex;
    align-items: center;
    margin-bottom: 8px;
  }

  #nova-avatar {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: linear-gradient(135deg, #7c83fd, #c084fc);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    margin-right: 10px;
    flex-shrink: 0;
  }

  #nova-name {
    font-size: 14px;
    font-weight: bold;
    color: #a5b4fc;
  }

  #nova-text {
    font-size: 16px;
    color: #f0f0f0;
    line-height: 1.5;
    min-height: 24px;
  }

  /* Typing indicator */
  .typing-dots {
    display: inline-flex;
    gap: 4px;
    align-items: center;
  }
  .typing-dots span {
    width: 6px; height: 6px;
    background: #7c83fd;
    border-radius: 50%;
    animation: bounce 1.2s infinite;
  }
  .typing-dots span:nth-child(2) { animation-delay: 0.2s; }
  .typing-dots span:nth-child(3) { animation-delay: 0.4s; }

  @keyframes bounce {
    0%, 80%, 100% { transform: translateY(0); }
    40% { transform: translateY(-6px); }
  }
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to   { opacity: 1; transform: translateY(0); }
  }
  @keyframes slideUp {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0); }
  }
</style>
</head>
<body>
<div id="container">
  <div id="viewer-bubble">
    <div id="viewer-name">
      <span id="viewer-name-text"></span>
      <span id="platform-badge" class="badge"></span>
    </div>
    <div id="viewer-msg"></div>
  </div>

  <div id="nova-bubble">
    <div id="nova-header">
      <div id="nova-avatar">🌟</div>
      <div id="nova-name">Nova</div>
    </div>
    <div id="nova-text"></div>
  </div>
</div>

<script>
let hideTimer = null;
let lastTimestamp = 0;

async function poll() {
  try {
    const res  = await fetch('/state');
    const data = await res.json();

    if (data.timestamp > lastTimestamp) {
      lastTimestamp = data.timestamp;
      update(data);
    }
  } catch(e) {}
  setTimeout(poll, 300);
}

function update(data) {
  const vb = document.getElementById('viewer-bubble');
  const nb = document.getElementById('nova-bubble');

  // Viewer bubble
  if (data.username) {
    document.getElementById('viewer-name-text').textContent = data.username;
    document.getElementById('viewer-msg').textContent = data.viewer_msg || '';

    const badge = document.getElementById('platform-badge');
    const pmap  = { youtube: 'YT', tiktok: 'TikTok', twitch: 'Twitch', local: 'Local' };
    badge.textContent  = pmap[data.platform] || data.platform;
    badge.className    = 'badge badge-' + data.platform;

    vb.style.display = 'block';
  } else {
    vb.style.display = 'none';
  }

  // Nova bubble
  nb.style.display = 'block';
  const textEl = document.getElementById('nova-text');

  if (data.typing) {
    textEl.innerHTML = '<div class="typing-dots"><span></span><span></span><span></span></div>';
  } else {
    textEl.textContent = data.message;
  }

  // Auto-hide setelah 12 detik
  if (hideTimer) clearTimeout(hideTimer);
  if (!data.typing && data.message) {
    hideTimer = setTimeout(() => {
      nb.style.display = 'none';
      vb.style.display = 'none';
    }, 12000);
  }
}

poll();
</script>
</body>
</html>
"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self._send(200, "text/html", HTML_OVERLAY.encode())
        elif self.path == "/state":
            with _state_lock:
                data = dict(_state)
            self._send(200, "application/json", json.dumps(data).encode())
        else:
            self._send(404, "text/plain", b"Not found")

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # Suppress access logs


class OverlayServer:
    def __init__(self, port: int = 7860):
        self.port   = port
        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._server = HTTPServer(("localhost", self.port), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        print(f"  🌐 Overlay: http://localhost:{self.port}")
        print(f"     → Tambahkan ke OBS: Browser Source → URL di atas")

    def stop(self):
        if self._server:
            self._server.shutdown()

    def set_typing(self, username: str = "", viewer_msg: str = "", platform: str = ""):
        """Tampilkan animasi typing."""
        with _state_lock:
            _state["typing"]     = True
            _state["username"]   = username
            _state["viewer_msg"] = viewer_msg
            _state["platform"]   = platform
            _state["message"]    = ""
            _state["timestamp"]  = time.time()

    def set_message(self, message: str, username: str = "", viewer_msg: str = "", platform: str = ""):
        """Tampilkan pesan Nova."""
        with _state_lock:
            _state["typing"]     = False
            _state["message"]    = message
            _state["username"]   = username
            _state["viewer_msg"] = viewer_msg
            _state["platform"]   = platform
            _state["timestamp"]  = time.time()

    def clear(self):
        with _state_lock:
            _state["message"]  = ""
            _state["username"] = ""
            _state["typing"]   = False
            _state["timestamp"] = time.time()
