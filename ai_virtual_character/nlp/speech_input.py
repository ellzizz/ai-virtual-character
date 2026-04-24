"""
Speech Input (STT) - Speech-to-Text menggunakan SpeechRecognition
Mendukung: Google STT (online), Sphinx (offline), atau Whisper (lokal)
"""
import threading
import queue
import time
from enum import Enum
from typing import Optional, Callable


class STTBackend(Enum):
    GOOGLE   = "google"    # Google Web Speech API (gratis, butuh internet)
    WHISPER  = "whisper"   # OpenAI Whisper lokal (akurat, butuh install)
    SPHINX   = "sphinx"    # CMU Sphinx (offline, akurasi rendah)
    DISABLED = "disabled"


class SpeechInputResult:
    def __init__(self, text: str = "", success: bool = True, error: str = ""):
        self.text    = text
        self.success = success
        self.error   = error

    def __bool__(self):
        return self.success and bool(self.text)


class SpeechInput:
    """
    Menangkap suara dari mikrofon dan mengubahnya menjadi teks.
    """

    def __init__(
        self,
        backend: STTBackend = STTBackend.GOOGLE,
        language: str = "id-ID",
        energy_threshold: int = 300,
        pause_threshold: float = 0.8,
    ):
        self.backend          = backend
        self.language         = language
        self.energy_threshold = energy_threshold
        self.pause_threshold  = pause_threshold
        self._recognizer      = None
        self._microphone      = None
        self._is_listening    = False
        self._setup()

    # ── Setup ────────────────────────────────────────────────────────────────

    def _setup(self):
        if self.backend == STTBackend.DISABLED:
            return
        try:
            import speech_recognition as sr
            self._sr = sr
            self._recognizer = sr.Recognizer()
            self._recognizer.energy_threshold = self.energy_threshold
            self._recognizer.pause_threshold  = self.pause_threshold
            self._recognizer.dynamic_energy_threshold = True

            # Coba pyaudio dulu, fallback ke sounddevice
            self._microphone = self._get_microphone(sr)
            if self._microphone is None:
                self.backend = STTBackend.DISABLED
                return

            print(f"✅ STT ({self.backend.value}) siap | bahasa: {self.language}")
            self._calibrate()
        except ImportError:
            print("⚠️  speech_recognition tidak tersedia.")
            print("    Install: python -m pip install SpeechRecognition pyaudio")
            self.backend = STTBackend.DISABLED
        except Exception as e:
            print(f"⚠️  STT gagal setup: {e}")
            self.backend = STTBackend.DISABLED

    def _get_microphone(self, sr):
        """Coba pyaudio, lalu sounddevice sebagai fallback."""
        # Coba pyaudio (standar)
        try:
            import pyaudio  # noqa: F401
            mic = sr.Microphone()
            print("   Mikrofon: pyaudio")
            return mic
        except ImportError:
            pass
        except Exception as e:
            print(f"   pyaudio error: {e}")

        # Fallback: sounddevice
        try:
            import sounddevice  # noqa: F401
            mic = sr.Microphone()
            print("   Mikrofon: sounddevice")
            return mic
        except ImportError:
            print("⚠️  Tidak ada library mikrofon.")
            print("    Opsi 1 (butuh Visual C++): python -m pip install pyaudio")
            print("    Opsi 2 (lebih mudah):      python -m pip install sounddevice soundfile numpy")
            return None
        except Exception as e:
            print(f"⚠️  Mikrofon tidak tersedia: {e}")
            return None

    def _calibrate(self, duration: float = 1.0):
        """Kalibrasi noise ambient mikrofon."""
        try:
            print("🎙️  Kalibrasi mikrofon...", end=" ", flush=True)
            with self._microphone as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=duration)
            print("selesai ✓")
        except Exception as e:
            print(f"(skip: {e})")

    # ── Public API ───────────────────────────────────────────────────────────

    @property
    def is_available(self) -> bool:
        return self.backend != STTBackend.DISABLED and self._recognizer is not None

    def listen_once(self, timeout: float = 5.0, phrase_limit: float = 15.0) -> SpeechInputResult:
        """
        Dengarkan satu kalimat dari mikrofon.
        Blocking sampai ada suara atau timeout.
        """
        if not self.is_available:
            return SpeechInputResult(success=False, error="STT tidak tersedia")

        try:
            with self._microphone as source:
                audio = self._recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_limit,
                )
            return self._recognize(audio)

        except self._sr.WaitTimeoutError:
            return SpeechInputResult(success=False, error="Timeout - tidak ada suara terdeteksi")
        except Exception as e:
            return SpeechInputResult(success=False, error=str(e))

    def listen_continuous(
        self,
        callback: Callable[[SpeechInputResult], None],
        stop_event: Optional[threading.Event] = None,
    ):
        """
        Mode mendengarkan terus-menerus di background thread.
        Setiap kalimat yang terdeteksi akan memanggil callback(result).
        """
        if not self.is_available:
            return

        if stop_event is None:
            stop_event = threading.Event()

        def _worker():
            self._is_listening = True
            print("🎙️  Mendengarkan... (tekan Ctrl+C untuk berhenti)")
            while not stop_event.is_set():
                result = self.listen_once(timeout=3.0)
                if result.success and result.text:
                    callback(result)
                elif result.error and "Timeout" not in result.error:
                    # Hanya log error non-timeout
                    pass
            self._is_listening = False

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return stop_event

    def stop(self):
        """Hentikan listening."""
        self._is_listening = False

    # ── Recognition backends ─────────────────────────────────────────────────

    def _recognize(self, audio) -> SpeechInputResult:
        """Kirim audio ke backend STT yang dipilih."""
        try:
            if self.backend == STTBackend.GOOGLE:
                text = self._recognizer.recognize_google(
                    audio, language=self.language
                )
            elif self.backend == STTBackend.WHISPER:
                text = self._recognize_whisper(audio)
            elif self.backend == STTBackend.SPHINX:
                text = self._recognizer.recognize_sphinx(audio)
            else:
                return SpeechInputResult(success=False, error="Backend tidak dikenal")

            return SpeechInputResult(text=text.strip(), success=True)

        except self._sr.UnknownValueError:
            return SpeechInputResult(success=False, error="Suara tidak dapat dipahami")
        except self._sr.RequestError as e:
            return SpeechInputResult(success=False, error=f"STT service error: {e}")
        except Exception as e:
            return SpeechInputResult(success=False, error=str(e))

    def _recognize_whisper(self, audio) -> str:
        """Gunakan OpenAI Whisper lokal."""
        try:
            import whisper
            import numpy as np
            import io
            import soundfile as sf

            # Konversi audio ke numpy array
            wav_data = audio.get_wav_data()
            audio_np, sr = sf.read(io.BytesIO(wav_data))
            if audio_np.ndim > 1:
                audio_np = audio_np.mean(axis=1)
            audio_np = audio_np.astype(np.float32)

            # Load model (cached setelah pertama kali)
            if not hasattr(self, "_whisper_model"):
                print("⏳ Memuat Whisper model (pertama kali mungkin lama)...")
                self._whisper_model = whisper.load_model("base")

            result = self._whisper_model.transcribe(
                audio_np,
                language="id" if "id" in self.language else None,
            )
            return result["text"]
        except ImportError:
            raise Exception("Install whisper: pip install openai-whisper soundfile")
