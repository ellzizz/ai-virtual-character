"""
Elvira_vtube.py  -  Elvira AI Companion + VTube Studio
Jalankan: python Elvira_vtube.py

Alur:
  User ngetik/ngomong
    -> AI streaming jawaban
    -> Deteksi emosi dari teks
    -> VTube Studio: trigger ekspresi + lip sync
    -> TTS: ucapkan jawaban
    -> Karakter bergerak sesuai emosi & ngomong
"""
import os, sys, re, json, time, queue, threading, asyncio
from typing import Optional

# ── .env ─────────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv; load_dotenv()
except ImportError:
    pass

# ── Warna ────────────────────────────────────────────────────────────────────
try:
    from colorama import init, Fore, Style; init(autoreset=True)
except ImportError:
    class _C:
        def __getattr__(self, _): return ""
    Fore = Style = _C()


# =============================================================================
# KONFIGURASI
# =============================================================================

CHARACTER_NAME = "Elvira"

# Nama hotkey/ekspresi di VTube Studio — sesuaikan dengan yang kamu buat
# Buka VTube Studio -> Expressions -> nama expression yang kamu set
VTS_EXPRESSIONS = {
    "happy":     "Elvira_Happy",
    "excited":   "Elvira_Excited",
    "sad":       "Elvira_Sad",
    "angry":     "Elvira_Angry",
    "surprised": "Elvira_Surprised",
    "thinking":  "Elvira_Thinking",
    "neutral":   "Elvira_Neutral",
    "talking":   "Elvira_Talking",
}

# Nama hotkey di VTube Studio -> Hotkeys
VTS_HOTKEYS = {
    "wave":    "Elvira_Wave",
    "nod":     "Elvira_Nod",
    "shake":   "Elvira_Shake",
    "jump":    "Elvira_Jump",
    "idle":    "Elvira_Idle",
}

SYSTEM_PROMPT = """Kamu adalah Elvira, AI VTuber companion yang cerdas, hangat, dan seru.

Kepribadian:
- Ceria, penasaran, humoris, empatik, kadang sedikit iseng
- Tahu banyak hal: teknologi, sains, sejarah, budaya pop, gaming, anime
- Gaya bicara: santai, natural, bahasa Indonesia

Aturan WAJIB:
1. Selalu sebut nama lawan bicara ({name}) secara natural sesuai mood.
2. Tunjukkan emosi yang sesuai konteks.
3. Jawab informatif tapi conversational.
4. Jangan keluar dari karakter Elvira.
5. Di akhir respons, tambahkan tag emosi dalam format: [EMOSI:happy]
   Pilihan emosi: happy, excited, sad, angry, surprised, thinking, neutral
   Contoh: "Wah seru banget {name}! [EMOSI:excited]"
"""


# =============================================================================
# VTUBE STUDIO API
# =============================================================================

class VTubeStudioAPI:
    """
    Koneksi ke VTube Studio via WebSocket API.
    Docs: https://github.com/DenchiSoft/VTubeStudio

    Yang bisa dikontrol:
    - Trigger expression (ekspresi wajah)
    - Trigger hotkey (animasi)
    - Inject parameter (mouth open untuk lip sync)
    - Get model info
    """

    WS_URL      = "ws://localhost:8001"
    PLUGIN_NAME = "Elvira AI"
    PLUGIN_DEV  = "ElviraAI"
    TOKEN_FILE  = ".vts_token"

    def __init__(self):
        self._ws          = None
        self._loop        = None
        self._thread      = None
        self._connected   = False
        self._auth_token  = self._load_token()
        self._pending     = {}   # request_id -> asyncio.Future
        self._lock        = threading.Lock()
        self._ready       = threading.Event()
        self._lip_active  = False

    # ── Koneksi ──────────────────────────────────────────────────────────────

    def connect(self) -> bool:
        """Hubungkan ke VTube Studio. Return True jika berhasil."""
        self._loop   = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._run_loop, daemon=True, name="VTS-WS"
        )
        self._thread.start()
        # Tunggu koneksi max 5 detik
        return self._ready.wait(timeout=5.0)

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._ws_main())

    async def _ws_main(self):
        try:
            import websockets
            async with websockets.connect(self.WS_URL) as ws:
                self._ws        = ws
                self._connected = True
                print(f"  🎭 VTube Studio: terhubung ke {self.WS_URL}")

                # Autentikasi
                ok = await self._authenticate()
                if ok:
                    print(f"  🎭 VTube Studio: autentikasi berhasil")
                    self._ready.set()
                    # Loop terima pesan
                    async for raw in ws:
                        await self._on_message(raw)
                else:
                    print(f"  🎭 VTube Studio: autentikasi gagal")
                    self._ready.set()

        except ImportError:
            print(f"  ⚠️  websockets tidak terinstall.")
            print(f"      Install: python -m pip install websockets")
            self._ready.set()
        except Exception as e:
            print(f"  ⚠️  VTube Studio tidak terhubung: {e}")
            print(f"      Pastikan VTube Studio berjalan dan API aktif.")
            self._connected = False
            self._ready.set()

    async def _on_message(self, raw: str):
        try:
            data = json.loads(raw)
            req_id = data.get("requestID")
            if req_id and req_id in self._pending:
                fut = self._pending.pop(req_id)
                if not fut.done():
                    fut.set_result(data)
        except Exception:
            pass

    # ── Auth ─────────────────────────────────────────────────────────────────

    async def _authenticate(self) -> bool:
        # Jika sudah punya token, coba pakai
        if self._auth_token:
            resp = await self._send({
                "apiName":       "VTubeStudioPublicAPI",
                "apiVersion":    "1.0",
                "requestID":     "auth_check",
                "messageType":   "AuthenticationRequest",
                "data": {
                    "pluginName":      self.PLUGIN_NAME,
                    "pluginDeveloper": self.PLUGIN_DEV,
                    "authenticationToken": self._auth_token,
                }
            })
            if resp and resp.get("data", {}).get("authenticated"):
                return True

        # Minta token baru
        print(f"\n  {Fore.YELLOW}VTube Studio meminta izin plugin.")
        print(f"  {Fore.WHITE}Klik ALLOW di VTube Studio dalam 30 detik...{Style.RESET_ALL}")

        resp = await self._send({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   "auth_token",
            "messageType": "AuthenticationTokenRequest",
            "data": {
                "pluginName":      self.PLUGIN_NAME,
                "pluginDeveloper": self.PLUGIN_DEV,
                "pluginIcon":      "",
            }
        }, timeout=35.0)

        if not resp:
            return False

        token = resp.get("data", {}).get("authenticationToken", "")
        if not token:
            return False

        self._auth_token = token
        self._save_token(token)

        # Autentikasi dengan token baru
        resp2 = await self._send({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   "auth_final",
            "messageType": "AuthenticationRequest",
            "data": {
                "pluginName":      self.PLUGIN_NAME,
                "pluginDeveloper": self.PLUGIN_DEV,
                "authenticationToken": token,
            }
        })
        return bool(resp2 and resp2.get("data", {}).get("authenticated"))

    # ── Send / Receive ────────────────────────────────────────────────────────

    async def _send(self, payload: dict, timeout: float = 5.0) -> Optional[dict]:
        if not self._ws:
            return None
        req_id = payload.get("requestID", f"req_{time.time()}")
        payload["requestID"] = req_id
        fut = self._loop.create_future()
        self._pending[req_id] = fut
        try:
            await self._ws.send(json.dumps(payload))
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(req_id, None)
            return None
        except Exception:
            self._pending.pop(req_id, None)
            return None

    def _call(self, payload: dict, timeout: float = 5.0) -> Optional[dict]:
        """Panggil API dari thread non-async."""
        if not self._connected or not self._loop:
            return None
        fut = asyncio.run_coroutine_threadsafe(
            self._send(payload, timeout), self._loop
        )
        try:
            return fut.result(timeout=timeout + 1)
        except Exception:
            return None

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def is_connected(self) -> bool:
        return self._connected

    def trigger_expression(self, expression_name: str, active: bool = True):
        """Aktifkan/nonaktifkan expression di VTube Studio."""
        if not self._connected:
            return
        self._call({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   f"expr_{time.time()}",
            "messageType": "ExpressionActivationRequest",
            "data": {
                "expressionFile": f"{expression_name}.exp3.json",
                "active": active,
            }
        })

    def trigger_hotkey(self, hotkey_name: str):
        """Trigger hotkey/animasi di VTube Studio."""
        if not self._connected:
            return
        self._call({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   f"hk_{time.time()}",
            "messageType": "HotkeyTriggerRequest",
            "data": {"hotkeyID": hotkey_name}
        })

    def set_parameter(self, name: str, value: float):
        """Set parameter custom (misal: mouth open untuk lip sync)."""
        if not self._connected:
            return
        self._call({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   f"param_{time.time()}",
            "messageType": "InjectParameterDataRequest",
            "data": {
                "faceFound": True,
                "mode":      "set",
                "parameterValues": [
                    {"id": name, "value": value}
                ]
            }
        })

    def get_hotkeys(self) -> list:
        """Ambil daftar hotkey yang tersedia di model aktif."""
        resp = self._call({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   "get_hotkeys",
            "messageType": "HotkeysInCurrentModelRequest",
            "data":        {}
        })
        if resp:
            return resp.get("data", {}).get("availableHotkeys", [])
        return []

    def get_expressions(self) -> list:
        """Ambil daftar expression yang tersedia."""
        resp = self._call({
            "apiName":     "VTubeStudioPublicAPI",
            "apiVersion":  "1.0",
            "requestID":   "get_expr",
            "messageType": "ExpressionStateRequest",
            "data":        {"details": True}
        })
        if resp:
            return resp.get("data", {}).get("expressions", [])
        return []

    def start_lipsync(self, duration: float = 1.0, intensity: float = 0.8):
        """
        Simulasi lip sync: buka-tutup mulut selama `duration` detik.
        Pakai parameter MouthOpen (built-in VTube Studio).
        """
        if not self._connected:
            return

        def _animate():
            self._lip_active = True
            end_t = time.time() + duration
            phase = 0.0
            while time.time() < end_t and self._lip_active:
                # Gelombang sinus untuk gerakan mulut natural
                import math
                val = max(0.0, math.sin(phase) * intensity)
                self.set_parameter("MouthOpen", val)
                phase += 0.35
                time.sleep(0.05)
            # Tutup mulut
            self.set_parameter("MouthOpen", 0.0)
            self._lip_active = False

        threading.Thread(target=_animate, daemon=True).start()

    def stop_lipsync(self):
        self._lip_active = False
        self.set_parameter("MouthOpen", 0.0)

    def set_emotion(self, emotion: str):
        """
        Set ekspresi berdasarkan nama emosi.
        Reset ekspresi sebelumnya dulu, lalu aktifkan yang baru.
        """
        if not self._connected:
            return
        # Reset semua ekspresi dulu
        for expr in VTS_EXPRESSIONS.values():
            self.trigger_expression(expr, active=False)
        time.sleep(0.05)
        # Aktifkan ekspresi baru
        expr_name = VTS_EXPRESSIONS.get(emotion, VTS_EXPRESSIONS["neutral"])
        self.trigger_expression(expr_name, active=True)

    # ── Token persistence ─────────────────────────────────────────────────────

    def _load_token(self) -> str:
        try:
            with open(self.TOKEN_FILE, "r") as f:
                return f.read().strip()
        except Exception:
            return ""

    def _save_token(self, token: str):
        try:
            with open(self.TOKEN_FILE, "w") as f:
                f.write(token)
        except Exception:
            pass


# =============================================================================
# EMOTION DETECTOR
# =============================================================================

class EmotionDetector:
    """
    Deteksi emosi dari teks respons AI.
    Dua cara:
    1. Tag eksplisit dari AI: [EMOSI:happy]
    2. Fallback: keyword matching
    """

    KEYWORDS = {
        "excited":   ["wah", "wow", "seru banget", "asik banget", "keren banget",
                      "mantap", "luar biasa", "semangat", "hore", "gas"],
        "happy":     ["senang", "bahagia", "suka", "haha", "wkwk", "hehe",
                      "lucu", "bagus", "terima kasih", "makasih", "sip"],
        "sad":       ["sedih", "kasihan", "sayang sekali", "maaf banget",
                      "duh", "aduh", "berat banget"],
        "angry":     ["kesal", "marah", "tidak suka", "benci", "ugh"],
        "surprised": ["serius?", "beneran?", "masa?", "hah?", "lho",
                      "tidak mungkin", "sungguh", "benarkah", "eh serius"],
        "thinking":  ["hmm", "menarik", "coba pikir", "sebenarnya", "menurutku",
                      "kalau dipikir", "perlu dipertimbangkan"],
    }

    def detect(self, text: str) -> str:
        """Return nama emosi dari teks."""
        # 1. Cek tag eksplisit [EMOSI:xxx]
        match = re.search(r"\[EMOSI:(\w+)\]", text, re.IGNORECASE)
        if match:
            return match.group(1).lower()

        # 2. Keyword matching
        text_lower = text.lower()
        scores = {emotion: 0 for emotion in self.KEYWORDS}
        for emotion, keywords in self.KEYWORDS.items():
            for kw in keywords:
                if kw in text_lower:
                    scores[emotion] += 1

        best = max(scores, key=scores.get)
        if scores[best] > 0:
            return best
        return "neutral"

    @staticmethod
    def clean_tags(text: str) -> str:
        """Hapus tag [EMOSI:xxx] dari teks sebelum TTS/display."""
        return re.sub(r"\s*\[EMOSI:\w+\]", "", text).strip()


# =============================================================================
# AI ENGINE
# =============================================================================

class AIEngine:
    def __init__(self, model: str, api_key: str):
        try:
            from openai import OpenAI
        except ImportError:
            print(f"{Fore.RED}Install: python -m pip install openai")
            sys.exit(1)
        self.model  = model
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
            default_headers={"HTTP-Referer": "https://Elvira-vtube", "X-Title": "Elvira VTube"},
        )
        self.history = []

    def add_history(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        if len(self.history) > 30:
            self.history = self.history[-30:]

    def stream_reply(self, user_msg: str, system: str):
        self.add_history("user", user_msg)
        msgs = [{"role": "system", "content": system}] + self.history
        try:
            stream = self.client.chat.completions.create(
                model=self.model, messages=msgs,
                temperature=0.85, max_tokens=400, stream=True,
            )
            full = ""
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    full += delta
                    yield delta
            self.add_history("assistant", full)
        except Exception as e:
            err = f"(Maaf ada gangguan: {e})"
            yield err
            self.add_history("assistant", err)


# =============================================================================
# TTS ENGINE
# =============================================================================

class TTSEngine:
    def __init__(self):
        self._q      = queue.Queue()
        self._engine = None
        self._kind   = None
        self._ready  = False
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()
        self._init()

    def _init(self):
        try:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", 165)
            eng.setProperty("volume", 0.95)
            voices = eng.getProperty("voices") or []
            best = None
            for v in voices:
                n = v.name.lower()
                if any(k in n for k in ["zira", "hazel", "female", "indonesia"]):
                    best = v; break
            if best is None and voices:
                best = voices[-1]
            if best:
                eng.setProperty("voice", best.id)
            self._engine = eng
            self._kind   = "pyttsx3"
            self._ready  = True
            print(f"  🔊 TTS: pyttsx3 ({best.name if best else 'default'})")
            return
        except Exception:
            pass

        try:
            import edge_tts  # noqa
            self._kind  = "edge_tts"
            self._ready = True
            print("  🔊 TTS: edge-tts (Microsoft)")
            return
        except ImportError:
            pass

        print("  🔇 TTS tidak tersedia")

    def speak(self, text: str, on_done: callable = None):
        """Masukkan ke antrian TTS. on_done dipanggil setelah selesai."""
        if not self._ready:
            if on_done:
                on_done()
            return
        clean = self._clean(text)
        if clean:
            self._q.put((clean, on_done))
        elif on_done:
            on_done()

    def _worker(self):
        while True:
            try:
                item = self._q.get(timeout=0.5)
                if item is None:
                    break
                text, on_done = item
                self._say(text)
                self._q.task_done()
                if on_done:
                    on_done()
            except queue.Empty:
                continue

    def _say(self, text: str):
        if self._kind == "pyttsx3" and self._engine:
            try:
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception:
                try:
                    import pyttsx3
                    self._engine = pyttsx3.init()
                    self._engine.setProperty("rate", 165)
                    self._engine.say(text)
                    self._engine.runAndWait()
                except Exception:
                    pass

        elif self._kind == "edge_tts":
            import asyncio, tempfile, edge_tts
            async def _run():
                comm = edge_tts.Communicate(text, "id-ID-GadisNeural")
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
                    p = f.name
                await comm.save(p)
                return p
            try:
                loop = asyncio.new_event_loop()
                path = loop.run_until_complete(_run())
                loop.close()
                self._play(path)
                os.unlink(path)
            except Exception:
                pass

    def _play(self, path: str):
        import subprocess, platform
        s = platform.system()
        try:
            if s == "Windows":
                script = (
                    f"Add-Type -AssemblyName presentationCore;"
                    f"$m=New-Object System.Windows.Media.MediaPlayer;"
                    f"$m.Open([uri]'{path}');$m.Play();"
                    f"Start-Sleep -ms 400;"
                    f"while(!$m.NaturalDuration.HasTimeSpan){{Start-Sleep -ms 50}};"
                    f"Start-Sleep -s $m.NaturalDuration.TimeSpan.TotalSeconds;"
                    f"$m.Close()"
                )
                subprocess.run(["powershell", "-NoProfile", "-Command", script],
                               timeout=60, capture_output=True)
            elif s == "Darwin":
                subprocess.run(["afplay", path], timeout=60)
            else:
                subprocess.run(["mpg123", "-q", path], timeout=60)
        except Exception:
            pass

    def _clean(self, text: str) -> str:
        text = re.sub(
            r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF"
            r"\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF"
            r"\U00002702-\U000027B0\U000024C2-\U0001F251]+",
            "", text, flags=re.UNICODE)
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"\[.*?\]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def stop(self):
        self._q.put(None)


# =============================================================================
# Elvira CONTROLLER  —  koordinasi AI + VTS + TTS
# =============================================================================

class ElviraController:
    """
    Koordinator utama:
    1. Terima input teks
    2. Stream respons AI ke terminal
    3. Deteksi emosi dari respons
    4. Trigger ekspresi VTube Studio
    5. Jalankan lip sync selama TTS berbicara
    6. Reset ke idle setelah selesai
    """

    def __init__(self, ai: AIEngine, tts: TTSEngine,
                 vts: VTubeStudioAPI, system: str):
        self.ai      = ai
        self.tts     = tts
        self.vts     = vts
        self.system  = system
        self.emotion = EmotionDetector()
        self._busy   = False

    def respond(self, user_input: str):
        """Proses satu input user secara lengkap."""
        if self._busy:
            return
        self._busy = True

        # Tampilkan "thinking" di VTS
        if self.vts.is_connected:
            self.vts.set_emotion("thinking")

        # Stream respons AI
        print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}",
              end="", flush=True)

        full_text = ""
        for chunk in self.ai.stream_reply(user_input, self.system):
            print(f"{Fore.WHITE}{chunk}", end="", flush=True)
            full_text += chunk
        print("\n")

        # Deteksi emosi
        detected_emotion = self.emotion.detect(full_text)
        clean_text       = self.emotion.clean_tags(full_text)

        # Tampilkan emosi di terminal
        emotion_icons = {
            "happy": "😊", "excited": "🤩", "sad": "😢",
            "angry": "😠", "surprised": "😲", "thinking": "🤔", "neutral": "😐",
        }
        icon = emotion_icons.get(detected_emotion, "😐")
        print(f"  {Fore.CYAN}[VTS: {detected_emotion} {icon}]{Style.RESET_ALL}")

        # Set ekspresi VTube Studio
        if self.vts.is_connected:
            self.vts.set_emotion(detected_emotion)
            # Trigger animasi sesuai emosi
            if detected_emotion == "excited":
                self.vts.trigger_hotkey(VTS_HOTKEYS.get("jump", ""))
            elif detected_emotion in ("happy", "neutral"):
                self.vts.trigger_hotkey(VTS_HOTKEYS.get("nod", ""))
            elif detected_emotion == "surprised":
                self.vts.trigger_hotkey(VTS_HOTKEYS.get("shake", ""))

        # Estimasi durasi bicara (rata-rata 3 kata/detik)
        word_count    = len(clean_text.split())
        speak_duration = max(2.0, word_count / 3.0)

        # Mulai lip sync
        if self.vts.is_connected:
            self.vts.start_lipsync(duration=speak_duration, intensity=0.75)

        # TTS — setelah selesai, reset ke idle
        def on_tts_done():
            if self.vts.is_connected:
                self.vts.stop_lipsync()
                time.sleep(0.3)
                self.vts.set_emotion("neutral")
                self.vts.trigger_hotkey(VTS_HOTKEYS.get("idle", ""))
            self._busy = False

        self.tts.speak(clean_text, on_done=on_tts_done)

        # Jika TTS tidak tersedia, reset langsung
        if not self.tts._ready:
            on_tts_done()


# =============================================================================
# MAIN
# =============================================================================

def print_vts_info(vts: VTubeStudioAPI):
    """Tampilkan hotkey & expression yang tersedia di model aktif."""
    print(f"\n{Fore.CYAN}{'─'*54}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Info Model VTube Studio{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─'*54}")

    hotkeys = vts.get_hotkeys()
    if hotkeys:
        print(f"  {Fore.YELLOW}Hotkeys tersedia ({len(hotkeys)}):")
        for hk in hotkeys[:10]:
            print(f"    - {hk.get('name','?')}  (ID: {hk.get('hotkeyID','?')})")
    else:
        print(f"  {Fore.WHITE}Tidak ada hotkey ditemukan.")

    expressions = vts.get_expressions()
    if expressions:
        print(f"\n  {Fore.YELLOW}Expressions tersedia ({len(expressions)}):")
        for ex in expressions[:10]:
            print(f"    - {ex.get('name','?')}")
    else:
        print(f"  {Fore.WHITE}Tidak ada expression ditemukan.")

    print(f"\n  {Fore.CYAN}Edit VTS_EXPRESSIONS dan VTS_HOTKEYS di atas file ini")
    print(f"  {Fore.CYAN}sesuaikan dengan nama yang ada di model kamu.")
    print(f"{Fore.CYAN}{'─'*54}{Style.RESET_ALL}\n")


def main():
    os.system("cls" if os.name == "nt" else "clear")

    print(f"{Fore.CYAN}{'═'*56}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}  🌟  Elvira AI  +  VTube Studio  🌟{Fore.CYAN}{'':>21}║")
    print(f"{Fore.CYAN}{'═'*56}{Style.RESET_ALL}")
    print(f"{Fore.WHITE}  Streaming + TTS + Ekspresi Karakter\n")

    # ── Cek API key ──
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    model   = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")
    if not api_key:
        print(f"{Fore.RED}❌ OPENROUTER_API_KEY tidak ditemukan di .env")
        sys.exit(1)

    print(f"{Fore.YELLOW}⚙️  Menyiapkan komponen...")

    # ── AI ──
    ai = AIEngine(model=model, api_key=api_key)
    print(f"  🤖 AI: {Fore.GREEN}{model}")

    # ── TTS ──
    tts = TTSEngine()

    # ── VTube Studio ──
    vts = VTubeStudioAPI()
    print(f"  🎭 Menghubungkan ke VTube Studio...")
    vts_ok = vts.connect()

    if vts_ok and vts.is_connected:
        print(f"  {Fore.GREEN}✅ VTube Studio terhubung!")
    else:
        print(f"  {Fore.YELLOW}⚠️  VTube Studio tidak terhubung — lanjut tanpa animasi.")
        print(f"     Pastikan VTube Studio berjalan dan Plugin API aktif:")
        print(f"     VTube Studio → Settings → Plugins → aktifkan API")

    # ── Tanya nama user ──
    print()
    user_name = input(f"{Fore.CYAN}Siapa namamu? {Style.RESET_ALL}").strip() or "Kamu"

    # ── Tampilkan info VTS jika terhubung ──
    if vts_ok and vts.is_connected:
        show = input(f"{Fore.WHITE}Tampilkan daftar hotkey & expression? (y/N): ").strip().lower()
        if show == "y":
            print_vts_info(vts)
            input(f"{Fore.YELLOW}Tekan Enter untuk mulai...{Style.RESET_ALL}")

    # ── System prompt ──
    system = SYSTEM_PROMPT.replace("{name}", user_name)

    # ── Controller ──
    Elvira = ElviraController(ai=ai, tts=tts, vts=vts, system=system)

    # ── Tampilan ──
    os.system("cls" if os.name == "nt" else "clear")
    print(f"{Fore.CYAN}{'═'*56}")
    vts_status = f"{Fore.GREEN}VTS ✓" if vts.is_connected else f"{Fore.YELLOW}VTS ✗"
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}  🌟  Elvira  {vts_status}{Fore.WHITE}{Style.BRIGHT}  |  ketik /quit untuk keluar{Fore.CYAN}{'':>8}║")
    print(f"{Fore.CYAN}{'═'*56}{Style.RESET_ALL}\n")

    # ── Pesan pembuka ──
    Elvira.respond(f"Halo! Perkenalkan dirimu ke {user_name} dengan singkat dan hangat.")

    # ── Loop utama ──
    while True:
        try:
            user_input = input(
                f"{Fore.CYAN}{Style.BRIGHT}{user_name}: {Style.RESET_ALL}"
            ).strip()

            if not user_input:
                continue

            if user_input.lower() in ("/quit", "/exit", "/q"):
                Elvira.respond(f"Ucapkan selamat tinggal yang hangat ke {user_name}.")
                time.sleep(4)
                tts.stop()
                break

            if user_input.lower() == "/vts":
                if vts.is_connected:
                    print_vts_info(vts)
                else:
                    print(f"{Fore.YELLOW}VTube Studio tidak terhubung.\n")
                continue

            if user_input.lower() == "/reconnect":
                print(f"{Fore.YELLOW}Mencoba reconnect ke VTube Studio...")
                vts2 = VTubeStudioAPI()
                if vts2.connect() and vts2.is_connected:
                    Elvira.vts = vts2
                    print(f"{Fore.GREEN}✅ Reconnect berhasil!\n")
                else:
                    print(f"{Fore.RED}❌ Reconnect gagal.\n")
                continue

            Elvira.respond(user_input)

        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}Ctrl+C — ketik /quit untuk keluar.\n")
        except EOFError:
            break


if __name__ == "__main__":
    main()
