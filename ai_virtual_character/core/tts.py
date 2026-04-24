"""
Text-to-Speech - mengubah teks jawaban AI menjadi suara
Supports: pyttsx3 (offline/Windows), gTTS (online), edge-tts (online, kualitas tinggi)
"""
import re
import threading
import queue
import time
from enum import Enum
from typing import Optional


class TTSBackend(Enum):
    PYTTSX3  = "pyttsx3"   # Offline, Windows SAPI / macOS / Linux espeak
    GTTS     = "gtts"      # Google TTS (online, mp3)
    EDGE_TTS = "edge_tts"  # Microsoft Edge TTS (online, kualitas tinggi, gratis)
    DISABLED = "disabled"


class TextToSpeech:
    """
    Mengubah teks menjadi suara.
    Antrian internal memastikan kalimat diucapkan berurutan
    tanpa memblokir thread utama.
    """

    def __init__(
        self,
        backend: TTSBackend = TTSBackend.DISABLED,
        lang: str = "id",
        voice_name: Optional[str] = None,
        rate: int = 165,
        volume: float = 0.95,
    ):
        self.backend    = backend
        self.lang       = lang
        self.voice_name = voice_name
        self.rate       = rate
        self.volume     = volume

        self._engine    = None
        self._tts_queue: queue.Queue = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self._setup()

    # ── Setup ────────────────────────────────────────────────────────────────

    def _setup(self):
        if self.backend == TTSBackend.PYTTSX3:
            self._setup_pyttsx3()
        elif self.backend == TTSBackend.GTTS:
            self._check_gtts()
        elif self.backend == TTSBackend.EDGE_TTS:
            self._check_edge_tts()

        if self.backend != TTSBackend.DISABLED:
            self._start_worker()

    def _setup_pyttsx3(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self.rate)
            self._engine.setProperty("volume", self.volume)
            self._set_best_voice()
            print(f"✅ TTS (pyttsx3) siap | rate={self.rate}")
        except ImportError:
            print("⚠️  pyttsx3 tidak tersedia. Install: pip install pyttsx3")
            self.backend = TTSBackend.DISABLED
        except Exception as e:
            print(f"⚠️  pyttsx3 error: {e}")
            self.backend = TTSBackend.DISABLED

    def _set_best_voice(self):
        """Pilih suara terbaik yang tersedia."""
        if not self._engine:
            return
        voices = self._engine.getProperty("voices")
        if not voices:
            return

        # Prioritas: nama yang diminta → Indonesia → perempuan (Zira/Hazel) → default
        preferred = None
        for v in voices:
            name_lower = v.name.lower()
            id_lower   = (v.id or "").lower()
            if self.voice_name and self.voice_name.lower() in name_lower:
                preferred = v
                break
            if "indonesia" in name_lower or "id-id" in id_lower:
                preferred = v
                break
        
        if preferred is None:
            # Cari suara perempuan
            for v in voices:
                name_lower = v.name.lower()
                if any(kw in name_lower for kw in ["zira", "hazel", "female", "eva", "susan"]):
                    preferred = v
                    break

        if preferred is None and voices:
            # Ambil suara terakhir (biasanya perempuan di Windows)
            preferred = voices[-1]

        if preferred:
            self._engine.setProperty("voice", preferred.id)
            print(f"   Suara: {preferred.name}")

    def _check_gtts(self):
        try:
            import gtts  # noqa: F401
            print("✅ TTS (gTTS) siap")
        except ImportError:
            print("⚠️  gTTS tidak tersedia. Install: pip install gtts")
            self.backend = TTSBackend.DISABLED

    def _check_edge_tts(self):
        try:
            import edge_tts  # noqa: F401
            print("✅ TTS (edge-tts) siap | suara berkualitas tinggi")
        except ImportError:
            print("⚠️  edge-tts tidak tersedia. Install: pip install edge-tts")
            self.backend = TTSBackend.DISABLED

    # ── Worker thread ────────────────────────────────────────────────────────

    def _start_worker(self):
        """Jalankan worker thread yang memproses antrian TTS."""
        self._stop_event.clear()
        self._worker_thread = threading.Thread(
            target=self._tts_worker, daemon=True, name="TTS-Worker"
        )
        self._worker_thread.start()

    def _tts_worker(self):
        """Worker loop: ambil teks dari queue, ucapkan."""
        while not self._stop_event.is_set():
            try:
                text = self._tts_queue.get(timeout=0.5)
                if text is None:  # sentinel untuk stop
                    break
                self._speak_sync(text)
                self._tts_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[TTS Worker] Error: {e}")

    # ── Public API ───────────────────────────────────────────────────────────

    def speak(self, text: str, block: bool = False):
        """
        Masukkan teks ke antrian TTS.
        block=True → tunggu sampai selesai diucapkan.
        """
        if self.backend == TTSBackend.DISABLED:
            return
        clean = self._clean_text(text)
        if not clean:
            return
        self._tts_queue.put(clean)
        if block:
            self._tts_queue.join()

    def speak_immediate(self, text: str):
        """Kosongkan antrian lalu ucapkan teks ini segera."""
        self._clear_queue()
        self.speak(text)

    def stop(self):
        """Hentikan TTS dan worker thread."""
        self._clear_queue()
        self._stop_event.set()
        self._tts_queue.put(None)  # sentinel

    def set_rate(self, rate: int):
        self.rate = rate
        if self.backend == TTSBackend.PYTTSX3 and self._engine:
            self._engine.setProperty("rate", rate)

    def set_volume(self, volume: float):
        self.volume = max(0.0, min(1.0, volume))
        if self.backend == TTSBackend.PYTTSX3 and self._engine:
            self._engine.setProperty("volume", self.volume)

    @property
    def is_enabled(self) -> bool:
        return self.backend != TTSBackend.DISABLED

    # ── Internal speak methods ───────────────────────────────────────────────

    def _speak_sync(self, text: str):
        """Ucapkan teks secara sinkron (dipanggil dari worker thread)."""
        if self.backend == TTSBackend.PYTTSX3:
            self._speak_pyttsx3(text)
        elif self.backend == TTSBackend.GTTS:
            self._speak_gtts(text)
        elif self.backend == TTSBackend.EDGE_TTS:
            self._speak_edge_tts(text)

    def _speak_pyttsx3(self, text: str):
        try:
            self._engine.say(text)
            self._engine.runAndWait()
        except RuntimeError:
            # Engine sudah berjalan, coba lagi
            try:
                self._engine.stop()
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as e:
                print(f"[pyttsx3] {e}")
        except Exception as e:
            print(f"[pyttsx3] {e}")

    def _speak_gtts(self, text: str):
        try:
            import tempfile
            import os
            from gtts import gTTS

            tts = gTTS(text=text, lang=self.lang, slow=False)
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                tmp_path = tmp.name
            tts.save(tmp_path)
            self._play_audio_file(tmp_path)
            os.unlink(tmp_path)
        except Exception as e:
            print(f"[gTTS] {e}")

    def _speak_edge_tts(self, text: str):
        """
        Microsoft Edge TTS - kualitas sangat baik, gratis, butuh internet.
        Suara Indonesia: id-ID-GadisNeural (perempuan), id-ID-ArdiNeural (laki-laki)
        """
        try:
            import asyncio
            import tempfile
            import os
            import edge_tts

            voice = self.voice_name or (
                "id-ID-GadisNeural" if self.lang == "id" else "en-US-JennyNeural"
            )

            async def _run():
                communicate = edge_tts.Communicate(text, voice)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                    tmp_path = tmp.name
                await communicate.save(tmp_path)
                return tmp_path

            # Jalankan async di thread ini
            try:
                loop = asyncio.get_event_loop()
                if loop.is_closed():
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            tmp_path = loop.run_until_complete(_run())
            self._play_audio_file(tmp_path)
            os.unlink(tmp_path)
        except Exception as e:
            print(f"[edge-tts] {e}")

    def _play_audio_file(self, filepath: str):
        """Putar file audio menggunakan player yang tersedia."""
        import subprocess
        import platform

        system = platform.system()
        played = False

        if system == "Windows":
            try:
                # Gunakan Windows Media Player via PowerShell
                script = (
                    f"$player = New-Object System.Media.SoundPlayer; "
                    f"Add-Type -AssemblyName presentationCore; "
                    f"$mp = New-Object System.Windows.Media.MediaPlayer; "
                    f"$mp.Open([System.Uri]'{filepath}'); "
                    f"$mp.Play(); "
                    f"Start-Sleep -Milliseconds 100; "
                    f"while ($mp.NaturalDuration.HasTimeSpan -eq $false) {{ Start-Sleep -Milliseconds 50 }}; "
                    f"Start-Sleep -Seconds $mp.NaturalDuration.TimeSpan.TotalSeconds; "
                    f"$mp.Close()"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", script],
                    check=True, capture_output=True, timeout=60
                )
                played = True
            except Exception:
                pass

            if not played:
                try:
                    # Fallback: pygame
                    import pygame
                    pygame.mixer.init()
                    pygame.mixer.music.load(filepath)
                    pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy():
                        time.sleep(0.1)
                    played = True
                except Exception:
                    pass

        elif system == "Darwin":
            try:
                subprocess.run(["afplay", filepath], check=True, timeout=60)
                played = True
            except Exception:
                pass

        else:  # Linux
            for player in ["mpg123", "mpg321", "ffplay", "aplay"]:
                try:
                    subprocess.run(
                        [player, "-q", filepath], check=True, timeout=60
                    )
                    played = True
                    break
                except (FileNotFoundError, subprocess.CalledProcessError):
                    continue

        if not played:
            try:
                from playsound import playsound
                playsound(filepath, block=True)
            except Exception as e:
                print(f"[Audio] Tidak bisa memutar audio: {e}")

    # ── Utilities ────────────────────────────────────────────────────────────

    def _clean_text(self, text: str) -> str:
        """Bersihkan teks dari emoji, markdown, dan karakter khusus."""
        # Hapus emoji
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"
            "\U0001F300-\U0001F5FF"
            "\U0001F680-\U0001F6FF"
            "\U0001F1E0-\U0001F1FF"
            "\U00002702-\U000027B0"
            "\U000024C2-\U0001F251"
            "\U0001F900-\U0001F9FF"
            "\U0001FA00-\U0001FA6F"
            "]+",
            flags=re.UNICODE,
        )
        text = emoji_pattern.sub("", text)
        # Hapus konten dalam kurung siku [...]
        text = re.sub(r"\[.*?\]", "", text)
        # Hapus markdown bold/italic
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"_{1,2}(.*?)_{1,2}", r"\1", text)
        # Hapus tanda baca berlebihan
        text = re.sub(r"[~`#]", "", text)
        # Normalisasi spasi
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _clear_queue(self):
        """Kosongkan antrian TTS."""
        while not self._tts_queue.empty():
            try:
                self._tts_queue.get_nowait()
                self._tts_queue.task_done()
            except queue.Empty:
                break

    def list_voices(self):
        """Tampilkan daftar suara yang tersedia (pyttsx3)."""
        if self.backend != TTSBackend.PYTTSX3 or not self._engine:
            print("Hanya tersedia untuk backend pyttsx3")
            return
        voices = self._engine.getProperty("voices")
        print(f"\n{'─'*50}")
        print(f"Daftar suara tersedia ({len(voices)} suara):")
        for i, v in enumerate(voices):
            print(f"  [{i}] {v.name}")
            print(f"       ID: {v.id}")
        print(f"{'─'*50}\n")
