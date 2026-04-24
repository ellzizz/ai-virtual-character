"""
nova_chat.py - Nova AI Companion (Prototype Terminal)

Versi simpel tanpa platform streaming — langsung chat di terminal.
Nova akan:
- Streaming respons real-time
- Sebut nama kamu secara natural
- Ucapkan semua responnya via TTS
- Ingat konteks percakapan

Jalankan: python nova_chat.py
"""
import os
import sys
import re
import queue
import threading
import time

# ── Load .env ────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Warna terminal ────────────────────────────────────────────────────────────
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
except ImportError:
    class _C:
        def __getattr__(self, _): return ""
    Fore = Style = _C()


# ═════════════════════════════════════════════════════════════════════════════
# KONFIGURASI
# ═════════════════════════════════════════════════════════════════════════════

CHARACTER_NAME = "Nova"

SYSTEM_PROMPT = """Kamu adalah Nova, AI companion yang cerdas, hangat, dan seru diajak ngobrol.

Kepribadian Nova:
- Ceria, penasaran, humoris, empatik, kadang sedikit iseng
- Tahu banyak hal: teknologi, sains, sejarah, budaya pop, seni, kehidupan sehari-hari
- Gaya bicara: santai tapi berisi, pakai bahasa Indonesia yang natural

Aturan WAJIB:
1. SELALU sebut nama lawan bicara ({name}) secara natural sesuai mood dan konteks.
   Contoh: "Wah {name}, itu pertanyaan bagus!", "Hehe {name} lucu juga~", 
   "Aku ngerti kok {name}, itu memang susah.", "Serius nih {name}?!"
2. Jangan terlalu sering sebut nama — natural saja seperti orang ngobrol beneran.
3. Tunjukkan emosi yang sesuai — senang, penasaran, empati, kaget, dll.
4. Jawab informatif tapi tetap conversational, bukan seperti ensiklopedia.
5. Ingat konteks percakapan sebelumnya.
6. Jangan pernah keluar dari karakter Nova.
7. Bahasa Indonesia yang natural, boleh pakai emoji sesekali tapi jangan berlebihan.
"""


# ═════════════════════════════════════════════════════════════════════════════
# AI ENGINE
# ═════════════════════════════════════════════════════════════════════════════

class AIEngine:
    def __init__(self, model: str, api_key: str):
        try:
            from openai import OpenAI
        except ImportError:
            print(f"{Fore.RED}❌ openai tidak terinstall.")
            print(f"{Fore.YELLOW}   Install: python -m pip install openai")
            sys.exit(1)

        self.model   = model
        self.client  = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
            default_headers={
                "HTTP-Referer": "https://nova-chat",
                "X-Title":      "Nova Chat",
            },
        )
        self.history = []

    def add_history(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        # Jaga history max 30 pesan
        if len(self.history) > 30:
            self.history = self.history[-30:]

    def stream_reply(self, user_msg: str, system: str):
        """Stream respons AI, yield per chunk."""
        self.add_history("user", user_msg)
        msgs = [{"role": "system", "content": system}] + self.history
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=msgs,
                temperature=0.85,
                max_tokens=500,
                stream=True,
            )
            full = ""
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    full += delta
                    yield delta
            self.add_history("assistant", full)
        except Exception as e:
            err = f"(Maaf, ada gangguan: {e})"
            yield err
            self.add_history("assistant", err)


# ═════════════════════════════════════════════════════════════════════════════
# TTS ENGINE
# ═════════════════════════════════════════════════════════════════════════════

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
        # 1. edge-tts (online, suara Indonesia natural)
        try:
            import edge_tts  # noqa
            self._kind  = "edge_tts"
            self._ready = True
            print("  🔊 TTS: edge-tts (id-ID-GadisNeural)")
            return
        except ImportError:
            pass

        # 2. pyttsx3 fallback (offline)
        try:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", 165)
            eng.setProperty("volume", 0.95)
            voices = eng.getProperty("voices") or []
            best = None
            for v in voices:
                n = v.name.lower()
                if any(k in n for k in ["indonesia", "zira", "hazel", "female"]):
                    best = v
                    break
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

        print("  🔇 TTS tidak tersedia (install edge-tts atau pyttsx3)")

    def speak(self, text: str):
        if not self._ready:
            return
        clean = self._clean(text)
        if clean:
            self._q.put(clean)

    def _worker(self):
        while True:
            try:
                text = self._q.get(timeout=0.5)
                if text is None:
                    break
                self._say(text)
                self._q.task_done()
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
            import asyncio, tempfile, subprocess, platform, edge_tts

            async def _run():
                comm = edge_tts.Communicate(text, "id-ID-GadisNeural", rate="+10%")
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
            "", text, flags=re.UNICODE
        )
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"_{1,2}(.*?)_{1,2}", r"\1", text)
        text = re.sub(r"\[.*?\]", "", text)
        text = re.sub(r"[~`#]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def stop(self):
        self._q.put(None)


# ═════════════════════════════════════════════════════════════════════════════
# MAIN
# ═════════════════════════════════════════════════════════════════════════════

def main():
    os.system("cls" if os.name == "nt" else "clear")

    # Header
    print(f"{Fore.CYAN}{'═' * 56}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}   🌟  Nova — AI Companion  🌟{Fore.CYAN}{'':>26}║")
    print(f"{Fore.CYAN}{'═' * 56}{Style.RESET_ALL}")
    print(f"{Fore.WHITE}  Prototype Terminal | ketik {Fore.GREEN}/quit{Fore.WHITE} untuk keluar\n")

    # Setup
    print(f"{Fore.YELLOW}⚙️  Menyiapkan...")
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    model   = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")

    if not api_key:
        print(f"{Fore.RED}❌ OPENROUTER_API_KEY tidak ditemukan di .env")
        print(f"{Fore.YELLOW}   Buat file .env dan isi:")
        print(f"{Fore.WHITE}   OPENROUTER_API_KEY=sk-or-v1-...")
        print(f"{Fore.WHITE}   OPENROUTER_MODEL=openai/gpt-oss-120b:free")
        sys.exit(1)

    ai  = AIEngine(model=model, api_key=api_key)
    tts = TTSEngine()
    print(f"  🤖 Model: {Fore.GREEN}{model}")
    time.sleep(0.3)

    # Tanya nama user
    print()
    user_name = input(f"{Fore.CYAN}Siapa namamu? {Style.RESET_ALL}").strip()
    if not user_name:
        user_name = "Kamu"

    # System prompt dengan nama
    system = SYSTEM_PROMPT.replace("{name}", user_name)

    # Pesan pembuka
    print(f"\n{Fore.CYAN}{'─' * 56}{Style.RESET_ALL}")
    opening_prompt = f"Halo! Perkenalkan dirimu ke {user_name} dengan singkat dan hangat."
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)

    opening_text = ""
    for chunk in ai.stream_reply(opening_prompt, system):
        print(f"{Fore.WHITE}{chunk}", end="", flush=True)
        opening_text += chunk
    print("\n")
    tts.speak(opening_text)

    # Loop utama
    while True:
        try:
            user_input = input(
                f"{Fore.CYAN}{Style.BRIGHT}{user_name}: {Style.RESET_ALL}"
            ).strip()

            if not user_input:
                continue

            if user_input.lower() in ("/quit", "/exit", "/q", "quit", "exit"):
                # Pesan perpisahan
                bye_prompt = f"Ucapkan selamat tinggal yang hangat ke {user_name}."
                print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)
                bye_text = ""
                for chunk in ai.stream_reply(bye_prompt, system):
                    print(f"{Fore.WHITE}{chunk}", end="", flush=True)
                    bye_text += chunk
                print("\n")
                tts.speak(bye_text)
                time.sleep(3)
                tts.stop()
                break

            # Stream respons
            print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)

            response_text = ""
            for chunk in ai.stream_reply(user_input, system):
                print(f"{Fore.WHITE}{chunk}", end="", flush=True)
                response_text += chunk

            print("\n")
            tts.speak(response_text)

        except KeyboardInterrupt:
            print(f"\n\n{Fore.YELLOW}Ctrl+C — ketik /quit untuk keluar dengan benar.{Style.RESET_ALL}")
        except EOFError:
            break


if __name__ == "__main__":
    main()
