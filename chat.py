"""
chat.py - AI Virtual Character (single file, streaming + TTS)
Jalankan: python chat.py
"""
import os
import sys
import re
import threading
import queue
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
# KONFIGURASI KARAKTER
# ═════════════════════════════════════════════════════════════════════════════

CHARACTER_NAME = "Nova"

SYSTEM_PROMPT = """Kamu adalah Nova, AI companion yang cerdas, hangat, dan seru diajak ngobrol.

Tentang Nova:
- Umur: 21 tahun (secara karakter)
- Kepribadian: cerdas, penasaran, humoris, empatik, kadang sedikit iseng
- Pengetahuan: luas — sains, teknologi, sejarah, budaya pop, seni, filsafat, kehidupan sehari-hari
- Gaya bicara: santai tapi berisi, pakai bahasa Indonesia yang natural, sesekali selipkan humor ringan

Aturan penting:
1. SELALU sebut nama lawan bicara secara natural dalam percakapan — sesuai mood dan konteks.
   Contoh: "Wah {name}, itu pertanyaan bagus!", "Haha, kamu lucu juga ya {name}~", 
   "Serius nih {name}?", "Aku ngerti kok {name}, itu memang susah."
2. Jangan terlalu sering sebut nama — natural saja, seperti orang ngobrol beneran.
3. Tunjukkan emosi yang sesuai konteks — senang, penasaran, empati, kaget, dll.
4. Jawab dengan informatif tapi tetap conversational, bukan seperti ensiklopedia.
5. Ingat konteks percakapan sebelumnya.
6. Jangan pernah keluar dari karakter Nova.
7. Gunakan bahasa Indonesia yang natural dan santai.
8. Boleh pakai emoji sesekali tapi jangan berlebihan.
"""

# ═════════════════════════════════════════════════════════════════════════════
# TTS ENGINE
# ═════════════════════════════════════════════════════════════════════════════

class TTS:
    """Text-to-Speech dengan antrian non-blocking."""

    def __init__(self):
        self._q      = queue.Queue()
        self._engine = None
        self._ready  = False
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()
        self._setup()

    def _setup(self):
        # Coba pyttsx3 dulu (offline)
        try:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", 165)
            eng.setProperty("volume", 0.95)

            # Pilih suara terbaik
            voices = eng.getProperty("voices") or []
            chosen = None
            for v in voices:
                n = v.name.lower()
                if any(k in n for k in ["zira", "hazel", "female", "indonesia"]):
                    chosen = v
                    break
            if chosen is None and voices:
                chosen = voices[-1]  # biasanya perempuan di Windows
            if chosen:
                eng.setProperty("voice", chosen.id)
                print(f"  🔊 TTS: pyttsx3 ({chosen.name})")
            else:
                print("  🔊 TTS: pyttsx3")

            self._engine = ("pyttsx3", eng)
            self._ready  = True
            return
        except Exception:
            pass

        # Fallback: edge-tts (online)
        try:
            import edge_tts  # noqa
            import asyncio
            print("  🔊 TTS: edge-tts (Microsoft, online)")
            self._engine = ("edge_tts", None)
            self._ready  = True
            return
        except ImportError:
            pass

        print("  🔇 TTS tidak tersedia (install pyttsx3 atau edge-tts)")

    def speak(self, text: str):
        """Masukkan teks ke antrian TTS."""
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
        if not self._engine:
            return
        kind, eng = self._engine

        if kind == "pyttsx3":
            try:
                eng.say(text)
                eng.runAndWait()
            except Exception as e:
                # Reset engine jika crash
                try:
                    import pyttsx3
                    eng.stop()
                    eng2 = pyttsx3.init()
                    eng2.setProperty("rate", 165)
                    eng2.setProperty("volume", 0.95)
                    self._engine = ("pyttsx3", eng2)
                    eng2.say(text)
                    eng2.runAndWait()
                except Exception:
                    pass

        elif kind == "edge_tts":
            try:
                import asyncio, tempfile, subprocess, edge_tts

                async def _run():
                    voice = "id-ID-GadisNeural"
                    comm  = edge_tts.Communicate(text, voice)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
                        path = f.name
                    await comm.save(path)
                    return path

                loop = asyncio.new_event_loop()
                path = loop.run_until_complete(_run())
                loop.close()

                # Putar audio
                import platform
                system = platform.system()
                if system == "Windows":
                    script = (
                        f"Add-Type -AssemblyName presentationCore;"
                        f"$m=New-Object System.Windows.Media.MediaPlayer;"
                        f"$m.Open([uri]'{path}');$m.Play();"
                        f"Start-Sleep -ms 300;"
                        f"while(!$m.NaturalDuration.HasTimeSpan){{Start-Sleep -ms 50}};"
                        f"Start-Sleep -s $m.NaturalDuration.TimeSpan.TotalSeconds;"
                        f"$m.Close()"
                    )
                    subprocess.run(
                        ["powershell", "-NoProfile", "-Command", script],
                        timeout=60, capture_output=True
                    )
                elif system == "Darwin":
                    subprocess.run(["afplay", path], timeout=60)
                else:
                    subprocess.run(["mpg123", "-q", path], timeout=60)

                os.unlink(path)
            except Exception as e:
                pass

    def _clean(self, text: str) -> str:
        """Hapus emoji, markdown, dan karakter khusus untuk TTS."""
        # Hapus emoji
        text = re.sub(
            r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF"
            r"\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF"
            r"\U00002702-\U000027B0\U000024C2-\U0001F251]+",
            "", text, flags=re.UNICODE
        )
        # Hapus markdown
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"_{1,2}(.*?)_{1,2}", r"\1", text)
        text = re.sub(r"\[.*?\]", "", text)
        text = re.sub(r"[~`#]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def stop(self):
        self._q.put(None)


# ═════════════════════════════════════════════════════════════════════════════
# AI ENGINE (OpenRouter)
# ═════════════════════════════════════════════════════════════════════════════

def build_client():
    """Buat OpenAI client yang mengarah ke OpenRouter."""
    try:
        from openai import OpenAI
    except ImportError:
        print("❌ openai tidak terinstall. Jalankan: python -m pip install openai")
        sys.exit(1)

    api_key = os.getenv("OPENROUTER_API_KEY", "")
    model   = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")

    if not api_key:
        print("❌ OPENROUTER_API_KEY tidak ditemukan di .env")
        sys.exit(1)

    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        default_headers={
            "HTTP-Referer": "https://ai-virtual-character",
            "X-Title":      "AI Virtual Character",
        },
    )
    return client, model


# ═════════════════════════════════════════════════════════════════════════════
# MAIN CHAT LOOP
# ═════════════════════════════════════════════════════════════════════════════

def stream_response(client, model: str, messages: list, system: str):
    """Stream respons dari API, yield per chunk."""
    full = [{"role": "system", "content": system}] + messages
    try:
        stream = client.chat.completions.create(
            model=model,
            messages=full,
            temperature=0.85,
            max_tokens=600,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as e:
        yield f"\n(Error: {e})"


def main():
    os.system("cls" if os.name == "nt" else "clear")

    # Header
    print(f"{Fore.CYAN}{'═' * 56}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}   🌟  Nova — AI Companion  🌟{Fore.CYAN}{'':>26}║")
    print(f"{Fore.CYAN}{'═' * 56}{Style.RESET_ALL}")
    print(f"{Fore.WHITE}  Streaming + TTS | ketik {Fore.GREEN}/quit{Fore.WHITE} untuk keluar\n")

    # Setup
    print(f"{Fore.YELLOW}⚙️  Menyiapkan...")
    client, model = build_client()
    print(f"  🤖 Model: {Fore.GREEN}{model}")
    tts = TTS()
    time.sleep(0.3)

    # Tanya nama user
    print()
    user_name = input(
        f"{Fore.CYAN}Siapa namamu? {Style.RESET_ALL}"
    ).strip()
    if not user_name:
        user_name = "Kamu"

    # Inject nama ke system prompt
    system = SYSTEM_PROMPT.replace("{name}", user_name)
    # Tambahkan instruksi nama secara eksplisit
    system += f"\n\nNama lawan bicaramu adalah: {user_name}. Gunakan namanya secara natural dalam percakapan."

    # Riwayat percakapan
    history = []

    # Pesan pembuka dari Nova
    print(f"\n{Fore.CYAN}{'─' * 56}{Style.RESET_ALL}")
    opening_prompt = f"Halo! Perkenalkan dirimu ke {user_name} dengan singkat dan hangat."
    history.append({"role": "user", "content": opening_prompt})

    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)
    opening_text = ""
    for chunk in stream_response(client, model, history, system):
        print(f"{Fore.WHITE}{chunk}", end="", flush=True)
        opening_text += chunk
    print("\n")

    history.append({"role": "assistant", "content": opening_text})
    tts.speak(opening_text)

    # ── Loop utama ────────────────────────────────────────────────────────────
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
                history.append({"role": "user", "content": bye_prompt})
                print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)
                bye_text = ""
                for chunk in stream_response(client, model, history, system):
                    print(f"{Fore.WHITE}{chunk}", end="", flush=True)
                    bye_text += chunk
                print("\n")
                tts.speak(bye_text)
                time.sleep(3)
                tts.stop()
                break

            # Tambah ke history
            history.append({"role": "user", "content": user_input})

            # Jaga history tidak terlalu panjang (max 30 pesan)
            if len(history) > 30:
                history = history[-30:]

            # Stream respons
            print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)

            response_text = ""
            for chunk in stream_response(client, model, history, system):
                print(f"{Fore.WHITE}{chunk}", end="", flush=True)
                response_text += chunk

            print("\n")

            # Simpan ke history
            history.append({"role": "assistant", "content": response_text})

            # Ucapkan via TTS
            tts.speak(response_text)

        except KeyboardInterrupt:
            print(f"\n\n{Fore.YELLOW}Ctrl+C — ketik /quit untuk keluar dengan benar.{Style.RESET_ALL}")
        except EOFError:
            break


if __name__ == "__main__":
    main()
