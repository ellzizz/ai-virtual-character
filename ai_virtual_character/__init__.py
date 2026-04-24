"""
AI Virtual Character - Python package for interactive AI characters
"""
__version__ = "1.0.0"
__author__ = "AI Virtual Character Project"

from .core.character_engine import CharacterEngine
from .core.ai_engine import AIEngine, BackendType
from .core.tts import TTSBackend
from .character.personality import Personality, PRESET_CHARACTERS
from .nlp.text_analyzer import TextAnalyzer, NLPResult, Intent, Sentiment
from .nlp.speech_input import SpeechInput, STTBackend

__all__ = [
    "CharacterEngine",
    "AIEngine",
    "BackendType",
    "TTSBackend",
    "Personality",
    "PRESET_CHARACTERS",
    "TextAnalyzer",
    "NLPResult",
    "Intent",
    "Sentiment",
    "SpeechInput",
    "STTBackend",
]
