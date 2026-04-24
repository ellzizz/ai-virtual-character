"""
Memory system - stores and retrieves conversation history
"""
import json
import os
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, field, asdict


@dataclass
class Message:
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    emotion: Optional[Dict] = None

    def to_dict(self) -> Dict:
        return asdict(self)


class ConversationMemory:
    """Manages short-term and long-term conversation memory."""

    def __init__(
        self,
        character_name: str,
        max_short_term: int = 20,
        memory_dir: str = "memory",
    ):
        self.character_name = character_name
        self.max_short_term = max_short_term
        self.memory_dir = memory_dir
        self.short_term: List[Message] = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        os.makedirs(memory_dir, exist_ok=True)
        self._load_summary()

    def add_message(self, role: str, content: str, emotion: Optional[Dict] = None):
        """Add a message to short-term memory."""
        msg = Message(role=role, content=content, emotion=emotion)
        self.short_term.append(msg)

        # Trim if exceeds limit
        if len(self.short_term) > self.max_short_term:
            self.short_term = self.short_term[-self.max_short_term:]

    def get_history(self) -> List[Dict]:
        """Get conversation history in OpenAI format."""
        return [
            {"role": msg.role, "content": msg.content}
            for msg in self.short_term
        ]

    def get_context_summary(self) -> str:
        """Get a brief summary of past interactions."""
        if not self.long_term_summary:
            return ""
        return f"\n[Ringkasan percakapan sebelumnya: {self.long_term_summary}]\n"

    def save_session(self):
        """Save current session to disk."""
        session_data = {
            "session_id": self.session_id,
            "character": self.character_name,
            "timestamp": datetime.now().isoformat(),
            "messages": [msg.to_dict() for msg in self.short_term],
        }
        filepath = os.path.join(
            self.memory_dir, f"{self.character_name}_{self.session_id}.json"
        )
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)
        print(f"\n💾 Percakapan disimpan: {filepath}")

    def load_last_session(self) -> bool:
        """Load the most recent session for this character."""
        pattern = f"{self.character_name}_"
        files = [
            f for f in os.listdir(self.memory_dir)
            if f.startswith(pattern) and f.endswith(".json")
        ]
        if not files:
            return False

        latest = sorted(files)[-1]
        filepath = os.path.join(self.memory_dir, latest)
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.short_term = [
            Message(**msg) for msg in data.get("messages", [])
        ]
        print(f"📂 Memuat sesi sebelumnya: {latest}")
        return True

    def _load_summary(self):
        """Load long-term summary if exists."""
        summary_file = os.path.join(
            self.memory_dir, f"{self.character_name}_summary.txt"
        )
        if os.path.exists(summary_file):
            with open(summary_file, "r", encoding="utf-8") as f:
                self.long_term_summary = f.read()
        else:
            self.long_term_summary = ""

    def clear(self):
        """Clear short-term memory."""
        self.short_term = []
        print("🗑️  Memori percakapan dihapus.")

    @property
    def message_count(self) -> int:
        return len(self.short_term)
