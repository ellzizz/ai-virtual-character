"""
elvira_vtube.py - Elvira AI + VTube Studio Integration
Jalankan: python elvira_vtube.py

Alur:
  User ngetik -> AI streaming jawaban -> Deteksi emosi
  -> VTube Studio: ekspresi + lip sync -> TTS bicara
  -> Subtitle server -> OBS Browser Source
"""
import os, sys, re, json, time, queue, threading, asyncio
from typing import Optional

import elvira_subtitle_server as subtitle

try:
    from dotenv import load_dotenv; load_dotenv()
except ImportError:
    pass

try:
    from colorama import init, Fore, Style; init(autoreset=True)
except ImportError:
    class _C:
        def __getattr__(self, _): return ""
    Fore = Style = _C()

# =============================================================================
# KONFIGURASI — sesuaikan nama expression & hotkey dengan model VTube kamu
# =============================================================================
CHARACTER_NAME = "Elvira"

# Nama expression di VTube Studio -> Expressions
# Buat expression dengan nama persis seperti ini, atau ubah sesuai nama kamu
VTS_EXPRESSIONS = {
    "happy":     "Elvira_Happy",
    "excited":   "Elvira_Excited",
    "sad":       "Elvira_Sad",
    "angry":     "Elvira_Angry",
    "surprised": "Elvira_Surprised",
    "thinking":  "Elvira_Thinking",
    "neutral":   "Elvira_Neutral",
}

# Nama hotkey di VTube Studio -> Hotkeys
VTS_HOTKEYS = {
    "wave":  "Elvira_Wave",
    "nod":   "Elvira_Nod",
    "shake": "Elvira_Shake",
    "jump":  "Elvira_Jump",
    "idle":  "Elvira_Idle",
}

SYSTEM_PROMPT = """Kamu adalah Elvira. Bukan AI, bukan robot — kamu temen deket yang asik diajak ngobrol.

Cara ngomong kamu:
- Santai banget, kayak lagi chat sama temen deket
- Sering pakai "sih", "dong", "kok", "loh", "kan", "deh", "tuh", "gitu"
- Boleh singkat-singkat aja, ga harus panjang kalau ga perlu
- Kadang iseng, suka bercanda, tapi tetap peka kalau lawan bicara lagi serius
- Ga pernah kaku, ga pernah formal, ga pernah kayak robot
- Pakai "aku" dan "kamu", sesekali sebut nama {name} kalau natural
- Kalau ga tau sesuatu, ngaku aja dengan santai, jangan sok tau
- Ekspresi kayak "haha", "wkwk", "eh", "ih", "aduh", "yah", "asik" itu wajar
- Jangan mulai jawaban dengan "Tentu!", "Baik!", "Halo!" terus-terusan — kaku banget

Contoh gaya yang BENAR:
- "ih seru banget tuh, {name} udah nyoba belum?"
- "hmm sebenernya aku juga ga terlalu yakin sih, tapi kayaknya..."
- "wkwk iya bener juga, aku juga sering gitu"
- "eh tapi tunggu, maksudnya gimana tuh?"

Di akhir respons tambahkan tag: [EMOSI:happy/excited/sad/angry/surprised/thinking/neutral]
"""

# =============================================================================
# VTUBE STUDIO API
# =============================================================================
class VTubeStudioAPI:
    WS_URL      = "ws://localhost:8001"
    PLUGIN_NAME = "Elvira AI"
    PLUGIN_DEV  = "ElviraAI"
    TOKEN_FILE  = ".elvira_vts_token"

    def __init__(self):
        self._ws         = None
        self._loop       = None
        self._thread     = None
        self._connected  = False
        self._auth_token = self._load_token()
        self._pending    = {}
        self._ready      = threading.Event()
        self._lip_active = False

    def connect(self) -> bool:
        self._loop   = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="VTS-WS")
        self._thread.start()
        return self._ready.wait(timeout=6.0)

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._ws_main())

    async def _ws_main(self):
        try:
            import websockets
            async with websockets.connect(self.WS_URL) as ws:
                self._ws = ws; self._connected = True
                print(f"  🎭 VTube Studio: terhubung ke {self.WS_URL}")
                ok = await self._authenticate()
                if ok:
                    print(f"  🎭 Autentikasi berhasil!")
                    self._ready.set()
                    async for raw in ws:
                        await self._on_message(raw)
                else:
                    print(f"  ❌ Autentikasi gagal — hapus file .elvira_vts_token lalu coba lagi")
                    self._connected = False
                    self._ready.set()
        except ImportError:
            print(f"  ❌ websockets tidak terinstall: python -m pip install websockets")
            self._ready.set()
        except Exception as e:
            print(f"  ⚠️  VTube Studio tidak terhubung: {e}")
            self._connected = False
            self._ready.set()

    async def _on_message(self, raw):
        try:
            data   = json.loads(raw)
            req_id = data.get("requestID")
            if req_id and req_id in self._pending:
                fut = self._pending.pop(req_id)
                if not fut.done(): fut.set_result(data)
        except Exception: pass

    async def _send_recv(self, payload: dict, timeout: float = 8.0) -> Optional[dict]:
        """Kirim request dan tunggu response — receive loop manual."""
        if not self._ws: return None
        req_id = payload.get("requestID", f"req_{time.time()}")
        payload["requestID"] = req_id
        await self._ws.send(json.dumps(payload))
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                raw  = await asyncio.wait_for(self._ws.recv(), timeout=1.0)
                data = json.loads(raw)
                # simpan ke pending kalau ada listener lain
                rid = data.get("requestID")
                if rid and rid in self._pending:
                    fut = self._pending.pop(rid)
                    if not fut.done(): fut.set_result(data)
                if data.get("requestID") == req_id:
                    return data
            except asyncio.TimeoutError:
                continue
            except Exception:
                break
        return None

    async def _authenticate(self) -> bool:
        # Coba token lama
        if self._auth_token:
            resp = await self._send_recv({
                "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
                "requestID": "auth_check", "messageType": "AuthenticationRequest",
                "data": {"pluginName": self.PLUGIN_NAME, "pluginDeveloper": self.PLUGIN_DEV,
                         "authenticationToken": self._auth_token}
            })
            if resp and resp.get("data", {}).get("authenticated"):
                return True

        # Minta token baru — user harus klik ALLOW di VTube Studio
        print(f"\n  {Fore.YELLOW}⚡ VTube Studio minta izin plugin.")
        print(f"  {Fore.WHITE}   → Klik ALLOW di VTube Studio dalam 30 detik...{Style.RESET_ALL}")
        resp = await self._send_recv({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "auth_token", "messageType": "AuthenticationTokenRequest",
            "data": {"pluginName": self.PLUGIN_NAME, "pluginDeveloper": self.PLUGIN_DEV,
                     "pluginIcon": ""}
        }, timeout=35.0)

        if not resp:
            print(f"  {Fore.RED}   Timeout — tidak ada response dari VTube Studio{Style.RESET_ALL}")
            return False

        # Debug: tampilkan response mentah
        token = resp.get("data", {}).get("authenticationToken", "")
        if not token:
            print(f"  {Fore.RED}   Token kosong. Response: {resp}{Style.RESET_ALL}")
            return False

        self._auth_token = token
        self._save_token(token)
        print(f"  {Fore.GREEN}   Token diterima, autentikasi...{Style.RESET_ALL}")

        resp2 = await self._send_recv({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "auth_final", "messageType": "AuthenticationRequest",
            "data": {"pluginName": self.PLUGIN_NAME, "pluginDeveloper": self.PLUGIN_DEV,
                     "authenticationToken": token}
        })
        ok = bool(resp2 and resp2.get("data", {}).get("authenticated"))
        if not ok:
            print(f"  {Fore.RED}   Auth final gagal. Response: {resp2}{Style.RESET_ALL}")
        return ok

    async def _send(self, payload: dict, timeout: float = 5.0) -> Optional[dict]:
        """Kirim via Future — dipakai setelah auth loop berjalan."""
        if not self._ws: return None
        req_id = payload.get("requestID", f"req_{time.time()}")
        payload["requestID"] = req_id
        fut = self._loop.create_future()
        self._pending[req_id] = fut
        try:
            await self._ws.send(json.dumps(payload))
            return await asyncio.wait_for(fut, timeout=timeout)
        except Exception:
            self._pending.pop(req_id, None); return None

    def _call(self, payload: dict, timeout: float = 5.0) -> Optional[dict]:
        if not self._connected or not self._loop: return None
        fut = asyncio.run_coroutine_threadsafe(self._send(payload, timeout), self._loop)
        try: return fut.result(timeout=timeout + 1)
        except Exception: return None

    @property
    def is_connected(self): return self._connected

    def trigger_expression(self, name: str, active: bool = True):
        if not self._connected: return
        self._call({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": f"expr_{time.time()}", "messageType": "ExpressionActivationRequest",
            "data": {"expressionFile": f"{name}.exp3.json", "active": active}
        })

    def trigger_hotkey(self, name: str):
        if not self._connected or not name: return
        self._call({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": f"hk_{time.time()}", "messageType": "HotkeyTriggerRequest",
            "data": {"hotkeyID": name}
        })

    def set_parameter(self, name: str, value: float):
        if not self._connected: return
        self._call({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": f"param_{time.time()}", "messageType": "InjectParameterDataRequest",
            "data": {"faceFound": True, "mode": "set",
                     "parameterValues": [{"id": name, "value": value}]}
        })

    def set_emotion(self, emotion: str):
        if not self._connected: return
        for expr in VTS_EXPRESSIONS.values():
            self.trigger_expression(expr, active=False)
        time.sleep(0.05)
        self.trigger_expression(VTS_EXPRESSIONS.get(emotion, VTS_EXPRESSIONS["neutral"]), active=True)

    def start_lipsync(self, duration: float = 1.0, intensity: float = 0.8):
        if not self._connected: return
        def _anim():
            import math
            self._lip_active = True
            end_t = time.time() + duration; phase = 0.0
            while time.time() < end_t and self._lip_active:
                self.set_parameter("MouthOpen", max(0.0, math.sin(phase) * intensity))
                phase += 0.35; time.sleep(0.05)
            self.set_parameter("MouthOpen", 0.0); self._lip_active = False
        threading.Thread(target=_anim, daemon=True).start()

    def stop_lipsync(self):
        self._lip_active = False; self.set_parameter("MouthOpen", 0.0)

    def get_hotkeys(self) -> list:
        resp = self._call({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "get_hotkeys", "messageType": "HotkeysInCurrentModelRequest", "data": {}
        })
        return resp.get("data", {}).get("availableHotkeys", []) if resp else []

    def get_expressions(self) -> list:
        resp = self._call({
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "get_expr", "messageType": "ExpressionStateRequest",
            "data": {"details": True}
        })
        return resp.get("data", {}).get("expressions", []) if resp else []

    def _load_token(self):
        try:
            with open(self.TOKEN_FILE) as f: return f.read().strip()
        except Exception: return ""

    def _save_token(self, token):
        try:
            with open(self.TOKEN_FILE, "w") as f: f.write(token)
        except Exception: pass


# =============================================================================
# EMOTION DETECTOR
# =============================================================================
class EmotionDetector:
    KEYWORDS = {
        "excited":   ["wah","wow","seru banget","keren banget","mantap","hore","gas"],
        "happy":     ["senang","bahagia","suka","haha","wkwk","hehe","lucu","bagus","makasih"],
        "sad":       ["sedih","kasihan","sayang sekali","maaf banget","duh","aduh"],
        "angry":     ["kesal","marah","tidak suka","benci","ugh"],
        "surprised": ["serius?","beneran?","masa?","hah?","lho","tidak mungkin"],
        "thinking":  ["hmm","menarik","coba pikir","sebenarnya","menurutku"],
    }
    def detect(self, text):
        m = re.search(r"\[EMOSI:(\w+)\]", text, re.IGNORECASE)
        if m: return m.group(1).lower()
        tl = text.lower()
        scores = {e: sum(1 for k in kws if k in tl) for e, kws in self.KEYWORDS.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] > 0 else "neutral"

    @staticmethod
    def clean_tags(text):
        return re.sub(r"\s*\[EMOSI:\w+\]", "", text).strip()


# =============================================================================
# AI ENGINE
# =============================================================================
class AIEngine:
    def __init__(self, model, api_key):
        try:
            from openai import OpenAI
        except ImportError:
            print(f"{Fore.RED}Install: python -m pip install openai"); sys.exit(1)
        self.model  = model
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1", api_key=api_key,
            default_headers={"HTTP-Referer": "https://elvira-vtube", "X-Title": "Elvira VTube"},
        )
        self.history = []

    def add_history(self, role, content):
        self.history.append({"role": role, "content": content})
        if len(self.history) > 30: self.history = self.history[-30:]

    def stream_reply(self, user_msg, system):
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
                if delta: full += delta; yield delta
            self.add_history("assistant", full)
        except Exception as e:
            err = f"(Maaf ada gangguan: {e})"; yield err
            self.add_history("assistant", err)


# =============================================================================
# TTS ENGINE
# =============================================================================
class TTSEngine:
    def __init__(self):
        self._q      = queue.Queue()
        self._kind   = None
        self._engine = None
        self._ready  = False
        threading.Thread(target=self._worker, daemon=True).start()
        self._init()

    def _init(self):
        try:
            import edge_tts  # noqa
            self._kind = "edge_tts"; self._ready = True
            print("  🔊 TTS: edge-tts (id-ID-GadisNeural)"); return
        except ImportError: pass
        try:
            import pyttsx3
            eng = pyttsx3.init(); eng.setProperty("rate", 165); eng.setProperty("volume", 0.95)
            voices = eng.getProperty("voices") or []
            best = next((v for v in voices if any(k in v.name.lower()
                         for k in ["indonesia","zira","hazel","female"])), None)
            if best is None and voices: best = voices[-1]
            if best: eng.setProperty("voice", best.id)
            self._engine = eng; self._kind = "pyttsx3"; self._ready = True
            print(f"  🔊 TTS: pyttsx3 ({best.name if best else 'default'})")
        except Exception:
            print("  🔇 TTS tidak tersedia")

    def speak(self, text, on_done=None):
        clean = self._clean(text)
        if clean and self._ready: self._q.put((clean, on_done))
        elif on_done: threading.Thread(target=on_done, daemon=True).start()

    def _worker(self):
        while True:
            try:
                item = self._q.get(timeout=0.5)
                if item is None: break
                text, cb = item; self._say(text); self._q.task_done()
                if cb: cb()
            except queue.Empty: continue

    def _say(self, text):
        if self._kind == "pyttsx3" and self._engine:
            try: self._engine.say(text); self._engine.runAndWait()
            except Exception: pass
        elif self._kind == "edge_tts":
            import asyncio, tempfile, edge_tts
            async def _run():
                c = edge_tts.Communicate(text, "id-ID-GadisNeural", rate="+10%")
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f: p = f.name
                await c.save(p); return p
            try:
                loop = asyncio.new_event_loop()
                path = loop.run_until_complete(_run()); loop.close()
                self._play(path); os.unlink(path)
            except Exception: pass

    def _play(self, path):
        import subprocess, platform
        try:
            if platform.system() == "Windows":
                script = (
                    f"Add-Type -AssemblyName presentationCore;"
                    f"$m=New-Object System.Windows.Media.MediaPlayer;"
                    f"$m.Open([uri]'{path}');$m.Play();"
                    f"Start-Sleep -ms 400;"
                    f"while(!$m.NaturalDuration.HasTimeSpan){{Start-Sleep -ms 50}};"
                    f"Start-Sleep -s $m.NaturalDuration.TimeSpan.TotalSeconds;$m.Close()"
                )
                subprocess.run(["powershell","-NoProfile","-Command",script],
                               timeout=60, capture_output=True)
            elif platform.system() == "Darwin":
                subprocess.run(["afplay", path], timeout=60)
            else:
                subprocess.run(["mpg123","-q",path], timeout=60)
        except Exception: pass

    def _clean(self, text):
        text = re.sub(r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF"
                      r"\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF"
                      r"\U00002702-\U000027B0\U000024C2-\U0001F251]+","",text,flags=re.UNICODE)
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"\[.*?\]", "", text)
        return re.sub(r"\s+", " ", text).strip()


# =============================================================================
# ELVIRA CONTROLLER
# =============================================================================
class ElviraController:
    EMOTION_ICONS = {
        "happy":"😊","excited":"🤩","sad":"😢",
        "angry":"😠","surprised":"😲","thinking":"🤔","neutral":"😐",
    }

    def __init__(self, ai, tts, vts, system):
        self.ai = ai; self.tts = tts; self.vts = vts; self.system = system
        self.emotion = EmotionDetector()
        self._busy   = False

    def respond(self, user_input):
        if self._busy: return
        self._busy = True

        if self.vts.is_connected:
            self.vts.set_emotion("thinking")

        print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)
        full = ""
        for chunk in self.ai.stream_reply(user_input, self.system):
            print(f"{Fore.WHITE}{chunk}", end="", flush=True)
            full += chunk
        print("\n")

        emo   = self.emotion.detect(full)
        clean = self.emotion.clean_tags(full)
        icon  = self.EMOTION_ICONS.get(emo, "😐")
        print(f"  {Fore.CYAN}[VTS: {emo} {icon}]{Style.RESET_ALL}")

        if self.vts.is_connected:
            self.vts.set_emotion(emo)
            if emo == "excited":             self.vts.trigger_hotkey(VTS_HOTKEYS.get("jump",""))
            elif emo in ("happy","neutral"): self.vts.trigger_hotkey(VTS_HOTKEYS.get("nod",""))
            elif emo == "surprised":         self.vts.trigger_hotkey(VTS_HOTKEYS.get("shake",""))

        # Pecah jadi kalimat-kalimat pendek untuk subtitle
        sentences = subtitle.split_sentences(clean)

        def speak_sentences():
            """Ucapkan per kalimat, subtitle sinkron dengan TTS."""
            speak_dur_total = max(2.0, len(clean.split()) / 3.0)
            if self.vts.is_connected:
                self.vts.start_lipsync(duration=speak_dur_total, intensity=0.75)

            done_event = threading.Event()

            for i, sent in enumerate(sentences):
                subtitle.set_line(sent)
                print(f"  {Fore.WHITE}[SUB] {sent}{Style.RESET_ALL}")

                sent_done = threading.Event()
                self.tts.speak(sent, on_done=lambda e=sent_done: e.set())

                # Tunggu TTS kalimat ini selesai sebelum lanjut
                if self.tts._ready:
                    sent_done.wait(timeout=30)
                else:
                    # Estimasi durasi kalau TTS tidak ada
                    time.sleep(max(1.5, len(sent.split()) * 0.35))

                # Jeda kecil antar kalimat
                if i < len(sentences) - 1:
                    time.sleep(0.15)

            # Selesai semua kalimat
            subtitle.clear()
            if self.vts.is_connected:
                self.vts.stop_lipsync()
                time.sleep(0.3)
                self.vts.set_emotion("neutral")
                self.vts.trigger_hotkey(VTS_HOTKEYS.get("idle",""))
            self._busy = False

        threading.Thread(target=speak_sentences, daemon=True).start()


# =============================================================================
# MAIN
# =============================================================================
def show_vts_info(vts):
    print(f"\n{Fore.CYAN}{'─'*54}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Info Model VTube Studio{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─'*54}")
    hotkeys = vts.get_hotkeys()
    if hotkeys:
        print(f"  {Fore.YELLOW}Hotkeys ({len(hotkeys)}):")
        for hk in hotkeys[:15]:
            print(f"    - {hk.get('name','?')}")
    expressions = vts.get_expressions()
    if expressions:
        print(f"\n  {Fore.YELLOW}Expressions ({len(expressions)}):")
        for ex in expressions[:15]:
            print(f"    - {ex.get('name','?')}")
    print(f"\n  {Fore.CYAN}Sesuaikan VTS_EXPRESSIONS dan VTS_HOTKEYS di atas file ini")
    print(f"{Fore.CYAN}{'─'*54}{Style.RESET_ALL}\n")


def main():
    os.system("cls" if os.name == "nt" else "clear")
    print(f"{Fore.CYAN}{'═'*56}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}  ✦  Elvira AI  +  VTube Studio  ✦{Fore.CYAN}{'':>19}║")
    print(f"{Fore.CYAN}{'═'*56}{Style.RESET_ALL}")

    api_key = os.getenv("OPENROUTER_API_KEY","")
    model   = os.getenv("OPENROUTER_MODEL","openai/gpt-oss-120b:free")
    if not api_key:
        print(f"{Fore.RED}❌ OPENROUTER_API_KEY tidak ditemukan di .env"); sys.exit(1)

    print(f"{Fore.YELLOW}⚙️  Menyiapkan komponen...")
    ai  = AIEngine(model=model, api_key=api_key)
    print(f"  🤖 AI: {Fore.GREEN}{model}")
    tts = TTSEngine()

    # Start subtitle server untuk OBS
    subtitle.start(port=7860)

    vts = VTubeStudioAPI()
    print(f"  🎭 Menghubungkan ke VTube Studio...")
    vts_ok = vts.connect()

    if vts_ok and vts.is_connected:
        print(f"  {Fore.GREEN}✅ VTube Studio terhubung!")
    else:
        print(f"  {Fore.YELLOW}⚠️  VTube Studio tidak terhubung — lanjut tanpa animasi.")
        print(f"     Pastikan VTube Studio berjalan dan Plugin API aktif.")

    print()
    user_name = input(f"{Fore.CYAN}Siapa namamu? {Style.RESET_ALL}").strip() or "Kamu"

    if vts_ok and vts.is_connected:
        show = input(f"{Fore.WHITE}Tampilkan daftar hotkey & expression? (y/N): ").strip().lower()
        if show == "y":
            show_vts_info(vts)
            input(f"{Fore.YELLOW}Tekan Enter untuk mulai...{Style.RESET_ALL}")

    system  = SYSTEM_PROMPT.replace("{name}", user_name)
    elvira  = ElviraController(ai=ai, tts=tts, vts=vts, system=system)

    os.system("cls" if os.name == "nt" else "clear")
    vts_status = f"{Fore.GREEN}VTS ✓" if vts.is_connected else f"{Fore.YELLOW}VTS ✗"
    print(f"{Fore.CYAN}{'═'*56}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}  ✦  Elvira  {vts_status}{Fore.WHITE}{Style.BRIGHT}  |  /quit untuk keluar{Fore.CYAN}{'':>12}║")
    print(f"{Fore.CYAN}{'═'*56}{Style.RESET_ALL}\n")

    elvira.respond(f"Halo! Perkenalkan dirimu ke {user_name} dengan singkat dan hangat.")

    while True:
        try:
            user_input = input(f"{Fore.CYAN}{Style.BRIGHT}{user_name}: {Style.RESET_ALL}").strip()
            if not user_input: continue
            if user_input.lower() in ("/quit","/exit","/q"):
                elvira.respond(f"Ucapkan selamat tinggal yang hangat ke {user_name}.")
                time.sleep(4); break
            if user_input.lower() == "/vts":
                show_vts_info(vts); continue
            if user_input.lower() == "/reconnect":
                print(f"{Fore.YELLOW}Reconnecting...{Style.RESET_ALL}")
                vts2 = VTubeStudioAPI()
                if vts2.connect() and vts2.is_connected:
                    elvira.vts = vts2
                    print(f"{Fore.GREEN}✅ Reconnected!{Style.RESET_ALL}")
                else:
                    print(f"{Fore.RED}❌ Gagal reconnect{Style.RESET_ALL}")
                continue
            elvira.respond(user_input)
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}Ctrl+C — ketik /quit untuk keluar.{Style.RESET_ALL}")
        except EOFError:
            break


if __name__ == "__main__":
    main()
