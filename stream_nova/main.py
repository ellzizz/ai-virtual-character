"""
stream_nova/main.py - Nova Stream AI
Jalankan: python stream_nova/main.py

Platform yang didukung:
  - YouTube Live  (butuh pytchat)
  - TikTok Live   (butuh TikTokLive)
  - Twitch        (butuh twitchio + OAuth token)
  - Local         (input manual, untuk testing)
"""
import os
import sys
import queue
import time
import threading

# Pastikan root project ada di path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
except ImportError:
    class _C:
        def __getattr__(self, _): return ""
    Fore = Style = _C()

from stream_nova.nova_core    import AIEngine, TTSEngine, CHARACTER_NAME, SYSTEM_PROMPT, PLATFORM_CONTEXT
from stream_nova.chat_readers import (
    YouTubeChatReader, TikTokChatReader, TwitchChatReader,
    LocalChatReader, ChatMessage
)
from stream_nova.overlay_server import OverlayServer


# ═════════════════════════════════════════════════════════════════════════════
# SETUP WIZARD
# ═════════════════════════════════════════════════════════════════════════════

def setup_wizard():
    os.system("cls" if os.name == "nt" else "clear")
    print(f"{Fore.CYAN}{'═'*58}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}   🌟  Nova Stream AI  —  Setup Wizard{Fore.CYAN}{'':>19}║")
    print(f"{Fore.CYAN}{'═'*58}{Style.RESET_ALL}\n")

    # ── API ──
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    model   = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")
    if not api_key:
        print(f"{Fore.RED}❌ OPENROUTER_API_KEY tidak ditemukan di .env!")
        sys.exit(1)
    print(f"  🤖 Model  : {Fore.GREEN}{model}{Style.RESET_ALL}")

    # ── Platform ──
    print(f"\n{Fore.CYAN}{'─'*58}")
    print(f"{Fore.WHITE}{Style.BRIGHT}  Pilih Platform Streaming{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'─'*58}")
    print(f"  {Fore.GREEN}[1]{Fore.WHITE} Local / Testing  (input manual dari terminal)")
    print(f"  {Fore.GREEN}[2]{Fore.WHITE} YouTube Live     (butuh Video ID)")
    print(f"  {Fore.GREEN}[3]{Fore.WHITE} TikTok Live      (butuh username TikTok)")
    print(f"  {Fore.GREEN}[4]{Fore.WHITE} Twitch           (butuh channel + OAuth token)")
    print(f"{Fore.CYAN}{'─'*58}")

    choice = input(f"{Fore.WHITE}Pilihan (1-4, default=1): ").strip() or "1"

    platform_cfg = {}
    if choice == "2":
        vid = input("YouTube Video ID (dari URL ?v=XXXXX): ").strip()
        if not vid:
            print(f"{Fore.RED}Video ID tidak boleh kosong!"); sys.exit(1)
        platform_cfg = {"platform": "youtube", "video_id": vid}

    elif choice == "3":
        uname = input("Username TikTok (tanpa @): ").strip().lstrip("@")
        if not uname:
            print(f"{Fore.RED}Username tidak boleh kosong!"); sys.exit(1)
        platform_cfg = {"platform": "tiktok", "username": uname}

    elif choice == "4":
        channel = input("Twitch channel name: ").strip().lstrip("#")
        token   = input("OAuth token (oauth:xxxxx dari https://twitchapps.com/tmi/): ").strip()
        if not channel or not token:
            print(f"{Fore.RED}Channel dan token tidak boleh kosong!"); sys.exit(1)
        platform_cfg = {"platform": "twitch", "channel": channel, "token": token}

    else:
        username = input(f"\n{Fore.WHITE}Nama kamu (untuk mode local): ").strip() or "Viewer"
        platform_cfg = {"platform": "local", "username": username}

    # ── Overlay ──
    print(f"\n{Fore.CYAN}{'─'*58}")
    overlay_choice = input(
        f"{Fore.WHITE}Aktifkan OBS overlay? (Y/n, default=Y): "
    ).strip().lower()
    use_overlay = overlay_choice != "n"

    # ── Chat filter ──
    print(f"\n{Fore.CYAN}{'─'*58}")
    print(f"{Fore.WHITE}Filter chat (Nova tidak akan balas semua chat, hanya yang terpilih)")
    cooldown_str = input(
        f"Cooldown antar respons dalam detik (default=8): "
    ).strip()
    try:
        cooldown = float(cooldown_str) if cooldown_str else 8.0
    except ValueError:
        cooldown = 8.0

    return {
        "api_key":     api_key,
        "model":       model,
        "platform_cfg": platform_cfg,
        "use_overlay": use_overlay,
        "cooldown":    cooldown,
    }


# ═════════════════════════════════════════════════════════════════════════════
# CHAT PROCESSOR
# ═════════════════════════════════════════════════════════════════════════════

class ChatProcessor:
    """
    Ambil pesan dari antrian, proses dengan AI, kirim ke TTS + overlay.
    Punya cooldown agar Nova tidak kewalahan.
    """

    def __init__(
        self,
        ai:       AIEngine,
        tts:      TTSEngine,
        overlay:  OverlayServer,
        system:   str,
        cooldown: float = 8.0,
    ):
        self.ai       = ai
        self.tts      = tts
        self.overlay  = overlay
        self.system   = system
        self.cooldown = cooldown
        self._q       = queue.Queue()
        self._last_t  = 0.0
        self._busy    = False
        self._thread  = threading.Thread(target=self._worker, daemon=True, name="Processor")
        self._thread.start()

    def push(self, msg: ChatMessage):
        """Masukkan pesan ke antrian."""
        # Jangan tumpuk terlalu banyak — max 5 antrian
        if self._q.qsize() < 5:
            self._q.put(msg)

    def _worker(self):
        while True:
            try:
                msg: ChatMessage = self._q.get(timeout=1.0)
            except queue.Empty:
                continue

            # Cooldown check
            elapsed = time.time() - self._last_t
            if elapsed < self.cooldown:
                time.sleep(self.cooldown - elapsed)

            self._busy = True
            self._process(msg)
            self._busy = False
            self._last_t = time.time()
            self._q.task_done()

    def _process(self, msg: ChatMessage):
        platform_label = {
            "youtube": "🔴 YT",
            "tiktok":  "🎵 TT",
            "twitch":  "💜 TW",
            "local":   "💬",
        }.get(msg.platform, "💬")

        # Print ke terminal
        print(f"\n{Fore.CYAN}{platform_label} {Fore.YELLOW}{msg.username}{Fore.WHITE}: {msg.message}")
        print(f"{Fore.MAGENTA}{Style.BRIGHT}{CHARACTER_NAME}: {Style.RESET_ALL}", end="", flush=True)

        # Tampilkan typing di overlay
        if self.overlay:
            self.overlay.set_typing(
                username=msg.username,
                viewer_msg=msg.message,
                platform=msg.platform,
            )

        # Stream respons AI
        full_response = ""
        prompt = f"[{msg.username} berkata]: {msg.message}"

        for chunk in self.ai.stream_reply(prompt, self.system):
            print(f"{Fore.WHITE}{chunk}", end="", flush=True)
            full_response += chunk

        print()  # newline setelah streaming selesai

        # Update overlay dengan respons lengkap
        if self.overlay:
            self.overlay.set_message(
                message=full_response,
                username=msg.username,
                viewer_msg=msg.message,
                platform=msg.platform,
            )

        # TTS
        self.tts.speak(full_response)


# ═════════════════════════════════════════════════════════════════════════════
# MAIN
# ═════════════════════════════════════════════════════════════════════════════

def main():
    cfg = setup_wizard()

    os.system("cls" if os.name == "nt" else "clear")
    print(f"{Fore.CYAN}{'═'*58}")
    print(f"{Fore.CYAN}║{Fore.WHITE}{Style.BRIGHT}   🌟  Nova Stream AI  —  Live!{Fore.CYAN}{'':>26}║")
    print(f"{Fore.CYAN}{'═'*58}{Style.RESET_ALL}")

    platform_cfg = cfg["platform_cfg"]
    platform     = platform_cfg["platform"]

    print(f"\n{Fore.YELLOW}⚙️  Menyiapkan komponen...")

    # ── AI ──
    ai = AIEngine(model=cfg["model"], api_key=cfg["api_key"])
    print(f"  🤖 AI: {Fore.GREEN}OpenRouter ({cfg['model']})")

    # ── TTS ──
    tts = TTSEngine()

    # ── Overlay ──
    overlay = None
    if cfg["use_overlay"]:
        overlay = OverlayServer(port=7860)
        overlay.start()

    # ── System prompt dengan konteks platform ──
    platform_ctx = PLATFORM_CONTEXT.get(platform, "")
    system = SYSTEM_PROMPT + f"\n\n{platform_ctx}"

    # ── Chat processor ──
    chat_q     = queue.Queue()
    processor  = ChatProcessor(
        ai=ai, tts=tts, overlay=overlay,
        system=system, cooldown=cfg["cooldown"]
    )

    # ── Chat reader ──
    reader = None
    if platform == "youtube":
        reader = YouTubeChatReader(platform_cfg["video_id"], chat_q)
        reader.start()
    elif platform == "tiktok":
        reader = TikTokChatReader(platform_cfg["username"], chat_q)
        reader.start()
    elif platform == "twitch":
        reader = TwitchChatReader(
            platform_cfg["channel"], platform_cfg["token"], chat_q
        )
        reader.start()

    # ── Pesan pembuka Nova ──
    print(f"\n{Fore.GREEN}✅ Nova siap! Platform: {platform.upper()}")
    if overlay:
        print(f"{Fore.CYAN}   OBS Browser Source → http://localhost:7860")
    print(f"{Fore.WHITE}   Cooldown: {cfg['cooldown']}s | Ketik /quit untuk berhenti\n")
    print(f"{Fore.CYAN}{'─'*58}{Style.RESET_ALL}")

    # Kirim pesan pembuka
    opening_msg = ChatMessage(
        platform=platform,
        username="System",
        message=f"Kamu baru saja mulai live streaming di {platform}. Sapa penonton dengan semangat!",
    )
    processor.push(opening_msg)

    # ── Loop utama ────────────────────────────────────────────────────────────
    try:
        if platform == "local":
            # Mode local: input dari terminal
            username = platform_cfg.get("username", "Viewer")
            while True:
                try:
                    user_input = input(
                        f"{Fore.CYAN}{Style.BRIGHT}{username}: {Style.RESET_ALL}"
                    ).strip()
                    if not user_input:
                        continue
                    if user_input.lower() in ("/quit", "/exit", "quit"):
                        break
                    chat_q.put(ChatMessage(
                        platform="local",
                        username=username,
                        message=user_input,
                    ))
                except (KeyboardInterrupt, EOFError):
                    break
        else:
            # Mode platform: forward dari chat_q ke processor
            print(f"{Fore.YELLOW}Menunggu chat masuk... (Ctrl+C untuk berhenti){Style.RESET_ALL}")
            while True:
                try:
                    msg = chat_q.get(timeout=1.0)
                    processor.push(msg)
                    chat_q.task_done()
                except queue.Empty:
                    continue
                except (KeyboardInterrupt, EOFError):
                    break

    except KeyboardInterrupt:
        pass

    # ── Cleanup ──
    print(f"\n{Fore.YELLOW}Menutup Nova Stream...")
    if reader:
        reader.stop()
    tts.stop()
    if overlay:
        overlay.stop()
    print(f"{Fore.CYAN}Sampai jumpa! 👋{Style.RESET_ALL}\n")


if __name__ == "__main__":
    main()
