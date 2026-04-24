"""
AI Engine - handles communication with LLM backend
Supports: OpenAI, OpenRouter, Ollama (local), and mock mode for testing
"""
import os
from typing import List, Dict, Optional, Generator
from enum import Enum


class BackendType(Enum):
    OPENAI      = "openai"
    OPENROUTER  = "openrouter"
    OLLAMA      = "ollama"
    MOCK        = "mock"


OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class AIEngine:
    """Handles LLM API calls for the virtual character."""

    def __init__(self, backend: BackendType = BackendType.MOCK, model: str = None):
        self.backend = backend
        self.model   = model
        self._client = None
        self._setup_client()

    def _setup_client(self):
        if self.backend == BackendType.OPENAI:
            self._setup_openai()
        elif self.backend == BackendType.OPENROUTER:
            self._setup_openrouter()
        elif self.backend == BackendType.OLLAMA:
            self._setup_ollama()

    def _setup_openai(self):
        try:
            from openai import OpenAI
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY tidak ditemukan di .env")
            self._client = OpenAI(api_key=api_key)
            self.model   = self.model or "gpt-4o-mini"
            print(f"✅ OpenAI terhubung (model: {self.model})")
        except ImportError:
            raise ImportError("Install: python -m pip install openai")

    def _setup_openrouter(self):
        try:
            from openai import OpenAI
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise ValueError("OPENROUTER_API_KEY tidak ditemukan di .env")
            self._client = OpenAI(
                base_url=OPENROUTER_BASE_URL,
                api_key=api_key,
                default_headers={
                    "HTTP-Referer": "https://ai-virtual-character",
                    "X-Title":      "AI Virtual Character",
                },
            )
            self.model = self.model or "openai/gpt-4o-mini"
            print(f"✅ OpenRouter terhubung (model: {self.model})")
        except ImportError:
            raise ImportError("Install: python -m pip install openai")

    def _setup_ollama(self):
        try:
            from openai import OpenAI
            self._client = OpenAI(
                base_url="http://localhost:11434/v1",
                api_key="ollama",
            )
            self.model = self.model or "llama3.2"
            print(f"✅ Ollama terhubung (model: {self.model})")
        except ImportError:
            raise ImportError("Install: python -m pip install openai")

    # ── Chat ─────────────────────────────────────────────────────────────────

    def chat(
        self,
        messages: List[Dict],
        system_prompt: str,
        temperature: float = 0.8,
        max_tokens: int = 500,
    ) -> str:
        if self.backend == BackendType.MOCK:
            return self._mock_response(messages)

        full_messages = [{"role": "system", "content": system_prompt}] + messages
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            print(f"[AI Engine] Error: {e}")
            return f"(Maaf, ada masalah koneksi: {e})"

    def chat_stream(
        self,
        messages: List[Dict],
        system_prompt: str,
        temperature: float = 0.8,
        max_tokens: int = 500,
    ) -> Generator[str, None, None]:
        if self.backend == BackendType.MOCK:
            for char in self._mock_response(messages):
                yield char
            return

        full_messages = [{"role": "system", "content": system_prompt}] + messages
        try:
            stream = self._client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            yield f"(Error: {e})"

    # ── Mock ─────────────────────────────────────────────────────────────────

    def _mock_response(self, messages: List[Dict]) -> str:
        last_user_msg = ""
        for msg in reversed(messages):
            if msg["role"] == "user":
                last_user_msg = msg["content"].lower()
                break

        responses = {
            "halo":         "Halo! Senang bertemu denganmu~ Ada yang bisa aku bantu hari ini? 😊",
            "hai":          "Hai hai! Apa kabar? Aku lagi semangat banget nih! ✨",
            "nama":         "Namaku sudah kamu tahu kan? Aku karakter virtualmu! 😄",
            "apa kabar":    "Aku baik-baik aja, makasih udah nanya! Kamu sendiri gimana?",
            "siapa":        "Aku adalah karakter virtual AI yang siap menemanimu! 🌟",
            "bye":          "Dadah! Sampai jumpa lagi ya~ Aku tunggu kamu balik! 👋",
            "terima kasih": "Sama-sama! Senang bisa membantu~ 😊",
        }
        for key, resp in responses.items():
            if key in last_user_msg:
                return resp
        return (
            "Hmm, menarik sekali! Cerita lebih banyak dong, aku penasaran~ 🤔 "
            "(Mode demo - hubungkan ke OpenRouter/OpenAI untuk respons penuh)"
        )
