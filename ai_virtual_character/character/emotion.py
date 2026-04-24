"""
Emotion system - tracks and updates character emotional state
"""
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Tuple
import random


class EmotionType(Enum):
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    NEUTRAL = "neutral"
    EXCITED = "excited"
    ANXIOUS = "anxious"
    CONTENT = "content"


@dataclass
class EmotionState:
    """Represents the current emotional state of the character."""

    primary: EmotionType = EmotionType.NEUTRAL
    intensity: float = 0.5  # 0.0 - 1.0
    valence: float = 0.5    # 0.0 (negative) - 1.0 (positive)
    arousal: float = 0.5    # 0.0 (calm) - 1.0 (excited)

    def to_dict(self) -> Dict:
        return {
            "emotion": self.primary.value,
            "intensity": round(self.intensity, 2),
            "valence": round(self.valence, 2),
            "arousal": round(self.arousal, 2),
        }

    def get_emoji(self) -> str:
        emoji_map = {
            EmotionType.HAPPY: "😊",
            EmotionType.SAD: "😢",
            EmotionType.ANGRY: "😠",
            EmotionType.SURPRISED: "😲",
            EmotionType.NEUTRAL: "😐",
            EmotionType.EXCITED: "🤩",
            EmotionType.ANXIOUS: "😰",
            EmotionType.CONTENT: "😌",
        }
        return emoji_map.get(self.primary, "😐")

    def describe(self) -> str:
        intensity_word = (
            "sedikit" if self.intensity < 0.4
            else "cukup" if self.intensity < 0.7
            else "sangat"
        )
        emotion_names = {
            EmotionType.HAPPY: "senang",
            EmotionType.SAD: "sedih",
            EmotionType.ANGRY: "marah",
            EmotionType.SURPRISED: "terkejut",
            EmotionType.NEUTRAL: "netral",
            EmotionType.EXCITED: "bersemangat",
            EmotionType.ANXIOUS: "cemas",
            EmotionType.CONTENT: "puas",
        }
        return f"{intensity_word} {emotion_names.get(self.primary, 'netral')}"


class EmotionEngine:
    """Manages emotion transitions and updates based on conversation."""

    # Keywords that trigger emotion changes
    EMOTION_TRIGGERS: Dict[EmotionType, list] = {
        EmotionType.HAPPY: [
            "senang", "bahagia", "suka", "cinta", "bagus", "keren", "mantap",
            "terima kasih", "makasih", "hebat", "luar biasa", "haha", "wkwk"
        ],
        EmotionType.SAD: [
            "sedih", "menangis", "kecewa", "gagal", "kehilangan", "pergi",
            "mati", "sakit", "susah", "sulit", "tidak bisa"
        ],
        EmotionType.ANGRY: [
            "marah", "kesal", "benci", "bodoh", "idiot", "menyebalkan",
            "tidak suka", "bosan", "capek"
        ],
        EmotionType.EXCITED: [
            "wow", "wah", "seru", "asik", "asyik", "main", "game", "liburan",
            "jalan-jalan", "makan", "nonton"
        ],
        EmotionType.SURPRISED: [
            "benarkah", "serius", "masa", "tidak mungkin", "sungguh",
            "beneran", "hah", "eh"
        ],
        EmotionType.ANXIOUS: [
            "takut", "khawatir", "cemas", "nervous", "gugup", "ujian",
            "deadline", "masalah"
        ],
    }

    def __init__(self, base_personality_valence: float = 0.6):
        self.state = EmotionState()
        self.base_valence = base_personality_valence
        self.history: list = []

    def analyze_text(self, text: str) -> EmotionType:
        """Detect emotion from text keywords."""
        text_lower = text.lower()
        scores: Dict[EmotionType, int] = {}

        for emotion, keywords in self.EMOTION_TRIGGERS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[emotion] = score

        if not scores:
            return EmotionType.NEUTRAL

        return max(scores, key=scores.get)

    def update(self, user_text: str, response_text: str) -> EmotionState:
        """Update emotion based on conversation."""
        detected = self.analyze_text(user_text + " " + response_text)

        # Smooth transition - don't change emotion too abruptly
        if detected != EmotionType.NEUTRAL:
            # Blend current with new emotion
            new_intensity = min(1.0, self.state.intensity + random.uniform(0.1, 0.3))
            self.state = EmotionState(
                primary=detected,
                intensity=new_intensity,
                valence=self._get_valence(detected),
                arousal=self._get_arousal(detected),
            )
        else:
            # Gradually return to baseline
            self.state.intensity = max(0.3, self.state.intensity - 0.1)
            if self.state.intensity < 0.35:
                self.state.primary = EmotionType.CONTENT
                self.state.valence = self.base_valence

        self.history.append(self.state.to_dict())
        return self.state

    def _get_valence(self, emotion: EmotionType) -> float:
        valence_map = {
            EmotionType.HAPPY: 0.9,
            EmotionType.SAD: 0.1,
            EmotionType.ANGRY: 0.15,
            EmotionType.SURPRISED: 0.6,
            EmotionType.NEUTRAL: 0.5,
            EmotionType.EXCITED: 0.85,
            EmotionType.ANXIOUS: 0.25,
            EmotionType.CONTENT: 0.75,
        }
        return valence_map.get(emotion, 0.5)

    def _get_arousal(self, emotion: EmotionType) -> float:
        arousal_map = {
            EmotionType.HAPPY: 0.7,
            EmotionType.SAD: 0.2,
            EmotionType.ANGRY: 0.9,
            EmotionType.SURPRISED: 0.85,
            EmotionType.NEUTRAL: 0.4,
            EmotionType.EXCITED: 0.95,
            EmotionType.ANXIOUS: 0.8,
            EmotionType.CONTENT: 0.3,
        }
        return arousal_map.get(emotion, 0.5)

    def get_emotion_context(self) -> str:
        """Return emotion context string to inject into prompts."""
        return (
            f"[Emosi saat ini: {self.state.describe()} {self.state.get_emoji()}. "
            f"Tunjukkan emosi ini secara natural dalam responmu.]"
        )
