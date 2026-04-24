"""
CLI Interface - terminal interaktif dengan dukungan input suara & teks
"""
import os
import sys
import time
import threading
from typing import Optional

# ── Colorama (warna terminal) ────────────────────────────────────────────────
try:
    from colorama import init, Fore, Back, Style
    init(autoreset=True)
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False
    class _FakeColor:
        def __getattr__(self, _): return ""
    Fore = Back = Style = _FakeColor()


# ── Helpers UI ───────────────────────────────────────────────────────────────

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def print_banner(character_name: str, emotion_emoji: str = "😊"):
    w = 62
    print(f"\n{Fore.CYAN}{'═' * w}")
    title = f"🎭  AI Virtual Character  {emotion_emoji}"
    pad = (w - 2 - len(title)) // 2
    print(f"{Fore.CYAN}║{' ' * pad}{Fore.WHITE}{Style.BRIGHT}{title}"
          f"{Fore.CYAN}{' ' * (w - 2 - pad - len(title))}║")
    sub = f"Karakter: {character_name}"
    pad2 = (w - 2 - len(sub)) // 2
    print(f"{Fore.CYAN}║{' ' * pad2}{Fore.YELLOW}{sub}"
          f"{Fore.CYAN}{' ' * (w - 2 - pad2 - len(sub))}║")
    print(f"{Fore.CYAN}║{' ' * (w - 2)}║")
    print(f"{Fore.CYAN}{'═' * w}{Style.RESET_ALL}")


def print_help():
    print(f"\n{Fore.YELLOW}📋 Perintah tersedia:")
    cmds = [
        ("/help",        "Tampilkan bantuan ini"),
        ("/status",      "Lihat status karakter & NLP"),
        ("/nlp",         "Tampilkan analisis NLP pesan terakhir"),
        ("/voice",       "Toggle mode input suara on/off"),
        ("/tts",         "Toggle Text-to-Speech on/off"),
        ("/voices",      "Daftar suara TTS tersedia"),
        ("/save",        "Simpan percakapan"),
        ("/clear",       "Hapus memori percakapan"),
        ("/reset",       "Reset tampilan layar"),
        ("/quit",        "Keluar dari program"),
    ]
    for cmd, desc in cmds:
        print(f"  {Fore.GREEN}{cmd:<18}{Fore.WHITE}{desc}")
    print()


def print_status(status: dict):
    print(f"\n{Fore.YELLOW}{'─' * 48}")
    print(f"{Fore.YELLOW}📊 Status Karakter")
    print(f"{Fore.YELLOW}{'─' * 48}")
    print(f"  Nama        : {Fore.WHITE}{status['name']}")
    emo = status['emotion']
    print(f"  Emosi       : {Fore.WHITE}{emo['emotion']} {status['emotion_emoji']} "
          f"(intensitas {emo['intensity']:.0%})")
    print(f"  Memori      : {Fore.WHITE}{status['messages_in_memory']} pesan")
    print(f"  AI Backend  : {Fore.WHITE}{status['ai_backend']}")
    print(f"  TTS         : {Fore.WHITE}{status['tts_backend']} "
          f"({'aktif' if status['tts_enabled'] else 'nonaktif'})")
    print(f"  NLP         : {Fore.WHITE}{'aktif' if status['nlp_enabled'] else 'nonaktif'}")
    if "last_nlp" in status:
        n = status["last_nlp"]
        print(f"\n  {Fore.CYAN}── NLP Terakhir ──")
        print(f"  Intent      : {Fore.WHITE}{n['intent']}")
        print(f"  Sentimen    : {Fore.WHITE}{n['sentiment']} ({n['score']:+.2f})")
        print(f"  Kata kunci  : {Fore.WHITE}{', '.join(n['keywords'])}")
    print(f"{Fore.YELLOW}{'─' * 48}\n")


def print_nlp_debug(nlp_result):
    if not nlp_result:
        print(f"{Fore.YELLOW}Belum ada analisis NLP.\n")
        return
    print(f"\n{Fore.CYAN}{'─' * 48}")
    print(f"{Fore.CYAN}🧠 Analisis NLP Terakhir")
    print(f"{Fore.CYAN}{'─' * 48}")
    print(f"  Teks asli   : {Fore.WHITE}{nlp_result.original_text}")
    print(f"  Intent      : {Fore.GREEN}{nlp_result.intent.value}")
    print(f"  Sentimen    : {Fore.WHITE}{nlp_result.sentiment.value} "
          f"(skor: {nlp_result.sentiment_score:+.2f})")
    print(f"  Pertanyaan  : {Fore.WHITE}{'ya' if nlp_result.is_question else 'tidak'}")
    if nlp_result.keywords:
        print(f"  Kata kunci  : {Fore.WHITE}{', '.join(nlp_result.keywords)}")
    if nlp_result.entities:
        ents = ", ".join(f"{e.label}={e.value}" for e in nlp_result.entities)
        print(f"  Entitas     : {Fore.WHITE}{ents}")
    if nlp_result.context_hint:
        print(f"  Hint AI     : {Fore.YELLOW}{nlp_result.context_hint}")
    print(f"{Fore.CYAN}{'─' * 48}\n")


# ── Setup wizards ────────────────────────────────────────────────────────────

def select_character() -> str:
    from ..character.personality import PRESET_CHARACTERS
    print(f"\n{Fore.CYAN}{'═' * 52}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Pilih Karakter Virtual{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'═' * 52}")
    chars = list(PRESET_CHARACTERS.items())
    for i, (key, char) in enumerate(chars, 1):
        print(f"\n  {Fore.GREEN}[{i}] {Fore.YELLOW}{Style.BRIGHT}{char.name}{Style.RESET_ALL}")
        print(f"      Usia: {char.age} | Gender: {char.gender}")
        print(f"      {char.backstory[:68]}...")
        print(f"      Sifat: {', '.join(char.traits[:3])}")
    print(f"\n  {Fore.GREEN}[{len(chars)+1}] {Fore.WHITE}Buat karakter sendiri")
    print(f"\n{Fore.CYAN}{'─' * 52}")
    while True:
        try:
            choice = input(f"{Fore.WHITE}Pilihan (1-{len(chars)+1}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(chars):
                return chars[idx][0]
            elif idx == len(chars):
                return "custom"
            print(f"{Fore.RED}Pilihan tidak valid.")
        except (ValueError, KeyboardInterrupt):
            print(f"{Fore.RED}Pilihan tidak valid.")


def create_custom_character():
    from ..character.personality import Personality
    print(f"\n{Fore.CYAN}{'═' * 52}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Buat Karakter Sendiri{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'═' * 52}\n")
    name        = input(f"{Fore.WHITE}Nama karakter: ").strip() or "Miku"
    age         = int(input("Usia: ").strip() or "18")
    gender      = input("Gender (laki-laki/perempuan): ").strip() or "perempuan"
    backstory   = input("Latar belakang singkat: ").strip() or "Karakter virtual yang ramah."
    traits_raw  = input("Sifat-sifat (pisah koma): ").strip()
    traits      = [t.strip() for t in traits_raw.split(",")] if traits_raw else ["ramah", "ceria"]
    speech_style= input("Gaya bicara: ").strip() or "kasual dan ramah"
    return Personality(
        name=name, age=age, gender=gender, backstory=backstory,
        traits=traits, speech_style=speech_style,
    )


def select_backend() -> tuple:
    from ..core.ai_engine import BackendType
    import os

    # Load .env jika belum
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    has_openrouter = bool(os.getenv("OPENROUTER_API_KEY"))
    has_openai     = bool(os.getenv("OPENAI_API_KEY"))
    env_model      = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")

    print(f"\n{Fore.CYAN}{'─' * 52}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Pilih AI Backend{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─' * 52}")
    print(f"  {Fore.GREEN}[1]{Fore.WHITE} Demo Mode    (tanpa API, untuk testing)")
    or_tag = f"{Fore.GREEN} ✓ key ada, model: {env_model}" if has_openrouter else ""
    print(f"  {Fore.GREEN}[2]{Fore.WHITE} OpenRouter{or_tag}{Fore.WHITE}")
    oa_tag = f"{Fore.GREEN} ✓ key terdeteksi" if has_openai else ""
    print(f"  {Fore.GREEN}[3]{Fore.WHITE} OpenAI{oa_tag}{Fore.WHITE}")
    print(f"  {Fore.GREEN}[4]{Fore.WHITE} Ollama       (model lokal)")
    print(f"{Fore.CYAN}{'─' * 52}")

    default = "2" if has_openrouter else "1"
    choice  = input(f"{Fore.WHITE}Pilihan (1-4, default={default}): ").strip() or default

    if choice == "2":
        # Langsung pakai model dari .env, tidak tanya lagi
        return BackendType.OPENROUTER, env_model
    elif choice == "3":
        model = input(f"Model OpenAI (default: gpt-4o-mini): ").strip() or "gpt-4o-mini"
        return BackendType.OPENAI, model
    elif choice == "4":
        model = input(f"Model Ollama (default: llama3.2): ").strip() or "llama3.2"
        return BackendType.OLLAMA, model
    return BackendType.MOCK, None


def select_tts() -> "TTSBackend":
    from ..core.tts import TTSBackend
    print(f"\n{Fore.CYAN}{'─' * 52}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Pilih Text-to-Speech{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─' * 52}")
    print(f"  {Fore.GREEN}[1]{Fore.WHITE} Nonaktif")
    print(f"  {Fore.GREEN}[2]{Fore.WHITE} pyttsx3   (offline, suara sistem)")
    print(f"  {Fore.GREEN}[3]{Fore.WHITE} gTTS      (online, Google, kualitas baik)")
    print(f"  {Fore.GREEN}[4]{Fore.WHITE} edge-tts  (online, Microsoft, kualitas terbaik)")
    print(f"{Fore.CYAN}{'─' * 52}")
    choice = input(f"{Fore.WHITE}Pilihan (1-4, default=1): ").strip() or "1"
    mapping = {
        "2": TTSBackend.PYTTSX3,
        "3": TTSBackend.GTTS,
        "4": TTSBackend.EDGE_TTS,
    }
    return mapping.get(choice, TTSBackend.DISABLED)


def select_stt() -> "STTBackend":
    from ..nlp.speech_input import STTBackend
    print(f"\n{Fore.CYAN}{'─' * 52}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Pilih Input Suara (STT){Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─' * 52}")
    print(f"  {Fore.GREEN}[1]{Fore.WHITE} Nonaktif  (input teks saja)")
    print(f"  {Fore.GREEN}[2]{Fore.WHITE} Google STT (online, akurat, butuh internet)")
    print(f"  {Fore.GREEN}[3]{Fore.WHITE} Whisper    (lokal, sangat akurat, butuh GPU/CPU)")
    print(f"{Fore.CYAN}{'─' * 52}")
    choice = input(f"{Fore.WHITE}Pilihan (1-3, default=1): ").strip() or "1"
    from ..nlp.speech_input import STTBackend
    mapping = {"2": STTBackend.GOOGLE, "3": STTBackend.WHISPER}
    return mapping.get(choice, STTBackend.DISABLED)


# ── Main CLI ─────────────────────────────────────────────────────────────────

def run_cli():
    # Load .env di awal sebelum apapun
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    from ..character.personality import PRESET_CHARACTERS
    from ..core.character_engine import CharacterEngine
    from ..core.tts import TTSBackend
    from ..nlp.speech_input import SpeechInput, STTBackend

    clear_screen()
    print(f"{Fore.CYAN}{Style.BRIGHT}")
    print("  ╔════════════════════════════════════════════╗")
    print("  ║      🎭  AI Virtual Character  v2.0       ║")
    print("  ║   Teks / Suara → NLP → AI → TTS Suara    ║")
    print("  ╚════════════════════════════════════════════╝")
    print(f"{Style.RESET_ALL}")

    # ── Wizard setup ──
    char_key    = select_character()
    personality = create_custom_character() if char_key == "custom" \
                  else PRESET_CHARACTERS[char_key]

    backend, model = select_backend()
    tts_backend    = select_tts()
    stt_backend    = select_stt()

    # Load sesi sebelumnya?
    load_session = False
    if os.path.exists("memory"):
        files = [f for f in os.listdir("memory")
                 if f.startswith(personality.name) and f.endswith(".json")]
        if files:
            ans = input(f"\n{Fore.WHITE}Lanjutkan sesi sebelumnya? (y/N): ").strip().lower()
            load_session = ans == "y"

    # ── Init engine ──
    print(f"\n{Fore.YELLOW}⏳ Memuat karakter dan pipeline NLP...")
    engine = CharacterEngine(
        personality=personality,
        ai_backend=backend,
        ai_model=model,
        tts_backend=tts_backend,
        load_last_session=load_session,
        nlp_enabled=True,
    )

    # ── Init STT ──
    stt = SpeechInput(backend=stt_backend, language="id-ID")
    voice_mode = stt.is_available  # aktif jika STT berhasil setup

    # ── Main loop ──
    clear_screen()
    status = engine.get_status()
    print_banner(personality.name, status["emotion_emoji"])

    mode_str = (f"{Fore.GREEN}🎙️ Suara+Teks" if voice_mode
                else f"{Fore.WHITE}⌨️  Teks saja")
    print(f"  Mode input : {mode_str}{Style.RESET_ALL}")
    print(f"  TTS        : {Fore.GREEN if status['tts_enabled'] else Fore.WHITE}"
          f"{'🔊 Aktif (' + status['tts_backend'] + ')' if status['tts_enabled'] else '🔇 Nonaktif'}"
          f"{Style.RESET_ALL}")
    print(f"\n{Fore.WHITE}Ketik {Fore.GREEN}/help{Fore.WHITE} untuk perintah. "
          f"{Fore.GREEN}/quit{Fore.WHITE} untuk keluar.\n")

    # Pesan pembuka
    opening = engine.chat(f"Halo {personality.name}! Perkenalkan dirimu secara singkat.")
    _print_char_msg(personality.name, opening, engine.emotion_engine.state.get_emoji())

    username = input(f"{Fore.WHITE}Nama panggilanmu (Enter untuk skip): ").strip() or "Kamu"
    print()

    while True:
        try:
            # ── Tampilkan prompt input ──
            if voice_mode:
                print(f"{Fore.CYAN}{Style.BRIGHT}{username} "
                      f"[{Fore.GREEN}ketik{Fore.CYAN}/{Fore.YELLOW}Enter=mic{Fore.CYAN}]: "
                      f"{Style.RESET_ALL}", end="", flush=True)
                user_input = input().strip()

                # Enter kosong → gunakan mikrofon
                if not user_input:
                    user_input = _listen_mic(stt)
                    if not user_input:
                        continue
            else:
                user_input = input(
                    f"{Fore.CYAN}{Style.BRIGHT}{username}: {Style.RESET_ALL}"
                ).strip()

            if not user_input:
                continue

            # ── Handle perintah ──
            if user_input.startswith("/"):
                cmd = user_input.lower().strip()

                if cmd in ("/quit", "/exit", "/q"):
                    ans = input(f"{Fore.YELLOW}Simpan percakapan? (y/N): ").strip().lower()
                    if ans == "y":
                        engine.save()
                    engine.stop()
                    print(f"\n{Fore.CYAN}Sampai jumpa! 👋{Style.RESET_ALL}\n")
                    break

                elif cmd == "/help":
                    print_help()
                elif cmd == "/status":
                    print_status(engine.get_status())
                elif cmd == "/nlp":
                    print_nlp_debug(engine.get_nlp_debug())
                elif cmd == "/save":
                    engine.save()
                elif cmd == "/clear":
                    engine.reset_memory()
                elif cmd == "/reset":
                    clear_screen()
                    print_banner(personality.name, engine.emotion_engine.state.get_emoji())
                elif cmd == "/voices":
                    engine.tts.list_voices()
                elif cmd == "/voice":
                    if stt.is_available:
                        voice_mode = not voice_mode
                        state = "aktif" if voice_mode else "nonaktif"
                        print(f"{Fore.GREEN}🎙️ Mode suara {state}\n")
                    else:
                        print(f"{Fore.RED}STT tidak tersedia. "
                              f"Install: pip install SpeechRecognition pyaudio\n")
                elif cmd == "/tts":
                    from ..core.tts import TTSBackend
                    if engine.tts.backend == TTSBackend.DISABLED:
                        print(f"{Fore.YELLOW}TTS sedang nonaktif. "
                              f"Restart program untuk mengaktifkan.\n")
                    else:
                        # Toggle dengan cara ganti backend sementara
                        print(f"{Fore.YELLOW}Untuk toggle TTS, restart program dan pilih opsi TTS.\n")
                else:
                    print(f"{Fore.RED}Perintah tidak dikenal. Ketik /help.\n")
                continue

            # ── Proses percakapan dengan streaming ──
            print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{personality.name} "
                  f"{engine.emotion_engine.state.get_emoji()}: "
                  f"{Style.RESET_ALL}", end="", flush=True)

            for chunk in engine.chat_stream(user_input):
                print(f"{Fore.WHITE}{chunk}", end="", flush=True)

            print("\n")

            # Tampilkan info NLP singkat jika ada
            nlp = engine.get_nlp_debug()
            if nlp:
                print(f"  {Fore.CYAN}[NLP: {nlp.intent.value} | "
                      f"{nlp.sentiment.value} {nlp.sentiment_score:+.2f} | "
                      f"kw: {', '.join(nlp.keywords[:3])}]{Style.RESET_ALL}\n")

        except KeyboardInterrupt:
            print(f"\n\n{Fore.YELLOW}Tekan Ctrl+C lagi atau ketik /quit untuk keluar.")
            try:
                time.sleep(1.2)
            except KeyboardInterrupt:
                engine.stop()
                print(f"\n{Fore.CYAN}Sampai jumpa! 👋{Style.RESET_ALL}\n")
                break
        except EOFError:
            break


# ── Helpers ──────────────────────────────────────────────────────────────────

def _print_char_msg(name: str, message: str, emoji: str = "😊"):
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{name} {emoji}: "
          f"{Style.RESET_ALL}{Fore.WHITE}{message}\n")


def _listen_mic(stt) -> str:
    """Dengarkan dari mikrofon dan kembalikan teks."""
    print(f"{Fore.YELLOW}🎙️  Mendengarkan... (bicara sekarang){Style.RESET_ALL}")
    result = stt.listen_once(timeout=6.0, phrase_limit=20.0)
    if result.success and result.text:
        print(f"{Fore.GREEN}✓ Terdengar: {Fore.WHITE}{result.text}")
        return result.text
    else:
        if result.error:
            print(f"{Fore.RED}✗ {result.error}")
        return ""
