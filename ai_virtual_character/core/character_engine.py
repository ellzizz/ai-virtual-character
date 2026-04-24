"""
Character Engine - orkestrator utama
Pipeline: Input (teks/suara) → NLP → AI → TTS (suara)
"""
from typing import Optional, Generator
from ..character.personality import Personality
from ..character.emotion import EmotionEngine
from ..character.memory import ConversationMemory
from ..nlp.text_analyzer import TextAnalyzer, NLPResult
from .ai_engine import AIEngine, BackendType
from .tts import TextToSpeech, TTSBackend


class CharacterEngine:
    """
    Orkestrator utama yang menghubungkan semua komponen:
    NLP Analyzer → AI Engine → TTS

    Alur lengkap:
    1. Terima input teks (dari keyboard atau STT)
    2. Analisis NLP: intent, sentimen, entitas, keyword
    3. Bangun system prompt dengan konteks NLP + emosi + memori
    4. Kirim ke AI Engine, dapatkan respons
    5. Update emosi berdasarkan percakapan
    6. Simpan ke memori
    7. Ucapkan respons via TTS
    """

    def __init__(
        self,
        personality: Personality,
        ai_backend: BackendType = BackendType.MOCK,
        ai_model: Optional[str] = None,
        tts_backend: TTSBackend = TTSBackend.DISABLED,
        memory_dir: str = "memory",
        load_last_session: bool = False,
        nlp_enabled: bool = True,
    ):
        self.personality  = personality
        self.nlp_enabled  = nlp_enabled

        # Komponen utama
        self.nlp          = TextAnalyzer() if nlp_enabled else None
        self.emotion_engine = EmotionEngine(
            base_personality_valence=personality.agreeableness
        )
        self.memory = ConversationMemory(
            character_name=personality.name,
            memory_dir=memory_dir,
        )
        self.ai  = AIEngine(backend=ai_backend, model=ai_model)
        self.tts = TextToSpeech(backend=tts_backend, lang=personality.language)

        # Simpan hasil NLP terakhir untuk debugging/status
        self._last_nlp: Optional[NLPResult] = None

        if load_last_session:
            self.memory.load_last_session()

        print(f"\n🎭 Karakter '{personality.name}' siap!")
        if nlp_enabled:
            print("🧠 NLP pipeline aktif")

    # ── System prompt builder ────────────────────────────────────────────────

    def _build_system_prompt(self, nlp_result: Optional[NLPResult] = None) -> str:
        """
        Bangun system prompt lengkap:
        kepribadian + memori + emosi + konteks NLP
        """
        parts = [self.personality.get_system_prompt()]

        # Konteks memori jangka panjang
        mem_ctx = self.memory.get_context_summary()
        if mem_ctx:
            parts.append(mem_ctx)

        # Konteks emosi saat ini
        parts.append(self.emotion_engine.get_emotion_context())

        # Konteks NLP (intent, sentimen, dll)
        if nlp_result:
            parts.append(f"\n{nlp_result.to_prompt_context()}")

        return "\n".join(parts)

    # ── Public chat API ──────────────────────────────────────────────────────

    def chat(self, user_input: str) -> str:
        """
        Proses input teks dan kembalikan respons karakter.
        Pipeline: teks → NLP → AI → TTS → return teks
        """
        # 1. Analisis NLP
        nlp_result = self._run_nlp(user_input)

        # 2. Simpan pesan user ke memori
        self.memory.add_message("user", user_input)

        # 3. Bangun system prompt dengan konteks NLP
        system_prompt = self._build_system_prompt(nlp_result)

        # 4. Dapatkan respons AI
        response = self.ai.chat(
            messages=self.memory.get_history(),
            system_prompt=system_prompt,
        )

        # 5. Update emosi
        emotion = self.emotion_engine.update(user_input, response)

        # 6. Simpan respons ke memori
        self.memory.add_message(
            "assistant", response, emotion=emotion.to_dict()
        )

        # 7. Ucapkan via TTS
        self.tts.speak(response)

        return response

    def chat_stream(self, user_input: str) -> Generator[str, None, None]:
        """
        Proses input teks dan stream respons karakter token per token.
        TTS dijalankan setelah respons lengkap terkumpul.
        """
        # 1. Analisis NLP
        nlp_result = self._run_nlp(user_input)

        # 2. Simpan pesan user
        self.memory.add_message("user", user_input)

        # 3. Bangun system prompt
        system_prompt = self._build_system_prompt(nlp_result)

        # 4. Stream respons AI
        full_response = ""
        for chunk in self.ai.chat_stream(
            messages=self.memory.get_history(),
            system_prompt=system_prompt,
        ):
            full_response += chunk
            yield chunk

        # 5. Update emosi
        emotion = self.emotion_engine.update(user_input, full_response)

        # 6. Simpan ke memori
        self.memory.add_message(
            "assistant", full_response, emotion=emotion.to_dict()
        )

        # 7. Ucapkan via TTS (non-blocking)
        self.tts.speak(full_response)

    # ── NLP helper ───────────────────────────────────────────────────────────

    def _run_nlp(self, text: str) -> Optional[NLPResult]:
        """Jalankan NLP pipeline dan simpan hasilnya."""
        if not self.nlp_enabled or self.nlp is None:
            return None
        result = self.nlp.analyze(text)
        self._last_nlp = result
        return result

    # ── Status & utilities ───────────────────────────────────────────────────

    def get_status(self) -> dict:
        """Dapatkan status lengkap karakter."""
        status = {
            "name"              : self.personality.name,
            "emotion"           : self.emotion_engine.state.to_dict(),
            "emotion_emoji"     : self.emotion_engine.state.get_emoji(),
            "messages_in_memory": self.memory.message_count,
            "ai_backend"        : self.ai.backend.value,
            "tts_enabled"       : self.tts.is_enabled,
            "tts_backend"       : self.tts.backend.value,
            "nlp_enabled"       : self.nlp_enabled,
        }
        if self._last_nlp:
            status["last_nlp"] = {
                "intent"   : self._last_nlp.intent.value,
                "sentiment": self._last_nlp.sentiment.value,
                "score"    : self._last_nlp.sentiment_score,
                "keywords" : self._last_nlp.keywords[:5],
            }
        return status

    def get_nlp_debug(self) -> Optional[NLPResult]:
        """Kembalikan hasil NLP terakhir untuk debugging."""
        return self._last_nlp

    def save(self):
        """Simpan sesi percakapan."""
        self.memory.save_session()

    def reset_memory(self):
        """Hapus memori percakapan."""
        self.memory.clear()

    def stop(self):
        """Bersihkan resource (hentikan TTS worker, dll)."""
        self.tts.stop()
