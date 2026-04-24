"""
chat_readers.py - Baca live chat dari YouTube, TikTok, Twitch
"""
import threading
import queue
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class ChatMessage:
    platform: str   # "youtube" | "tiktok" | "twitch" | "local"
    username: str
    message:  str
    timestamp: float = 0.0

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = time.time()


# ── Base Reader ───────────────────────────────────────────────────────────────

class BaseChatReader:
    """Base class untuk semua platform reader."""

    def __init__(self, out_queue: queue.Queue):
        self.q       = out_queue
        self._stop   = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        raise NotImplementedError

    def _push(self, username: str, message: str, platform: str):
        self.q.put(ChatMessage(
            platform=platform,
            username=username,
            message=message,
        ))


# ── YouTube Live Chat ─────────────────────────────────────────────────────────

class YouTubeChatReader(BaseChatReader):
    """
    Baca live chat YouTube menggunakan pytchat.
    Install: python -m pip install pytchat
    """

    def __init__(self, video_id: str, out_queue: queue.Queue):
        super().__init__(out_queue)
        self.video_id = video_id

    def _run(self):
        try:
            import pytchat
            chat = pytchat.create(video_id=self.video_id)
            print(f"  ✅ YouTube chat terhubung (video: {self.video_id})")
            while chat.is_alive() and not self._stop.is_set():
                for c in chat.get().sync_items():
                    if self._stop.is_set():
                        break
                    self._push(c.author.name, c.message, "youtube")
                time.sleep(0.5)
        except ImportError:
            print("  ❌ pytchat tidak tersedia. Install: python -m pip install pytchat")
        except Exception as e:
            print(f"  ❌ YouTube chat error: {e}")


# ── TikTok Live Chat ──────────────────────────────────────────────────────────

class TikTokChatReader(BaseChatReader):
    """
    Baca live chat TikTok menggunakan TikTokLive.
    Install: python -m pip install TikTokLive
    """

    def __init__(self, username: str, out_queue: queue.Queue):
        super().__init__(out_queue)
        self.username = username.lstrip("@")

    def _run(self):
        try:
            from TikTokLive import TikTokLiveClient
            from TikTokLive.events import CommentEvent, ConnectEvent

            client = TikTokLiveClient(unique_id=f"@{self.username}")

            @client.on(ConnectEvent)
            async def on_connect(event):
                print(f"  ✅ TikTok Live terhubung (@{self.username})")

            @client.on(CommentEvent)
            async def on_comment(event: CommentEvent):
                if not self._stop.is_set():
                    self._push(event.user.nickname, event.comment, "tiktok")

            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                loop.run_until_complete(client.start())
            except Exception as e:
                if not self._stop.is_set():
                    print(f"  ❌ TikTok error: {e}")
            finally:
                loop.close()

        except ImportError:
            print("  ❌ TikTokLive tidak tersedia. Install: python -m pip install TikTokLive")
        except Exception as e:
            print(f"  ❌ TikTok chat error: {e}")


# ── Twitch Chat ───────────────────────────────────────────────────────────────

class TwitchChatReader(BaseChatReader):
    """
    Baca chat Twitch menggunakan twitchio.
    Install: python -m pip install twitchio
    """

    def __init__(self, channel: str, token: str, out_queue: queue.Queue):
        super().__init__(out_queue)
        self.channel = channel.lstrip("#")
        self.token   = token

    def _run(self):
        try:
            import twitchio
            from twitchio.ext import commands

            push_fn = self._push
            stop_ev = self._stop

            class Bot(commands.Bot):
                def __init__(self_bot):
                    super().__init__(
                        token=self.token,
                        prefix="!",
                        initial_channels=[self.channel],
                    )

                async def event_ready(self_bot):
                    print(f"  ✅ Twitch chat terhubung (#{self.channel})")

                async def event_message(self_bot, message):
                    if stop_ev.is_set():
                        return
                    if message.echo:
                        return
                    push_fn(message.author.name, message.content, "twitch")

            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            bot = Bot()
            try:
                loop.run_until_complete(bot.start())
            except Exception as e:
                if not self._stop.is_set():
                    print(f"  ❌ Twitch error: {e}")
            finally:
                loop.close()

        except ImportError:
            print("  ❌ twitchio tidak tersedia. Install: python -m pip install twitchio")
        except Exception as e:
            print(f"  ❌ Twitch chat error: {e}")


# ── Local / Manual Input ──────────────────────────────────────────────────────

class LocalChatReader(BaseChatReader):
    """
    Input manual dari terminal — untuk testing tanpa platform.
    """

    def __init__(self, username: str, out_queue: queue.Queue):
        super().__init__(out_queue)
        self.username = username

    def _run(self):
        # Local reader tidak pakai thread — dihandle langsung di main loop
        pass
