"""
NLP Text Analyzer
Pipeline: teks masuk → intent detection → sentiment → entity → context enrichment
Menggunakan pendekatan rule-based + keyword yang ringan (tanpa model besar)
sehingga bisa jalan tanpa GPU.
"""
import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum


class Intent(Enum):
    GREETING      = "greeting"       # salam
    FAREWELL      = "farewell"       # pamit
    QUESTION      = "question"       # bertanya
    STATEMENT     = "statement"      # pernyataan
    COMPLIMENT    = "compliment"     # pujian
    COMPLAINT     = "complaint"      # keluhan
    REQUEST       = "request"        # permintaan
    EMOTIONAL     = "emotional"      # curhat/emosional
    JOKE          = "joke"           # bercanda
    UNKNOWN       = "unknown"


class Sentiment(Enum):
    POSITIVE  = "positive"
    NEGATIVE  = "negative"
    NEUTRAL   = "neutral"


@dataclass
class Entity:
    label: str   # PERSON, PLACE, TIME, TOPIC, NUMBER
    value: str


@dataclass
class NLPResult:
    """Hasil analisis NLP dari satu kalimat."""
    original_text: str
    cleaned_text: str
    intent: Intent
    sentiment: Sentiment
    sentiment_score: float          # -1.0 (negatif) sampai +1.0 (positif)
    entities: List[Entity] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    language: str = "id"
    is_question: bool = False
    context_hint: str = ""          # hint tambahan untuk AI

    def to_prompt_context(self) -> str:
        """Ubah hasil NLP jadi konteks tambahan untuk system prompt."""
        parts = []
        parts.append(f"Intent: {self.intent.value}")
        parts.append(f"Sentimen: {self.sentiment.value} ({self.sentiment_score:+.2f})")
        if self.entities:
            ent_str = ", ".join(f"{e.label}={e.value}" for e in self.entities)
            parts.append(f"Entitas: {ent_str}")
        if self.keywords:
            parts.append(f"Kata kunci: {', '.join(self.keywords[:5])}")
        if self.context_hint:
            parts.append(f"Konteks: {self.context_hint}")
        return "[NLP] " + " | ".join(parts)


# ─────────────────────────────────────────────
# Kamus kata untuk analisis
# ─────────────────────────────────────────────

_POSITIVE_WORDS = {
    "senang", "bahagia", "suka", "cinta", "sayang", "bagus", "keren", "mantap",
    "hebat", "luar biasa", "terima kasih", "makasih", "sip", "oke", "ok",
    "setuju", "benar", "betul", "tepat", "pintar", "cantik", "ganteng",
    "lucu", "seru", "asik", "asyik", "menyenangkan", "indah", "manis",
    "baik", "ramah", "sopan", "rajin", "semangat", "sukses", "berhasil",
    "wah", "wow", "kece", "top", "jos", "gas", "gass", "haha", "wkwk", "hehe",
}

_NEGATIVE_WORDS = {
    "sedih", "marah", "kesal", "benci", "bosan", "capek", "lelah", "susah",
    "sulit", "gagal", "buruk", "jelek", "bodoh", "idiot", "menyebalkan",
    "tidak suka", "tidak mau", "tidak bisa", "tidak tahu", "tidak mengerti",
    "kecewa", "sakit", "nyeri", "takut", "khawatir", "cemas", "stress",
    "stres", "pusing", "bingung", "galau", "mager", "males", "malas",
    "payah", "parah", "ancur", "hancur", "rugi", "salah", "keliru",
}

_GREETING_PATTERNS = [
    r"\b(halo|hai|hi|hey|hei|selamat\s+(pagi|siang|sore|malam)|assalamu|salam)\b",
    r"\b(apa kabar|gimana kabar|how are you)\b",
]

_FAREWELL_PATTERNS = [
    r"\b(bye|dadah|sampai jumpa|selamat tinggal|pamit|cabut|pulang|pergi)\b",
    r"\b(see you|goodbye|good bye|sampai ketemu)\b",
]

_QUESTION_PATTERNS = [
    r"\b(apa|siapa|dimana|kapan|kenapa|mengapa|bagaimana|gimana|berapa|apakah|adakah)\b",
    r"\?$",
    r"\b(boleh|bisa|mau|maukah|bisakah|dapatkah)\b.+\?",
]

_REQUEST_PATTERNS = [
    r"\b(tolong|mohon|minta|please|bisa|boleh|coba|dong|deh|nih)\b",
    r"\b(ceritakan|jelaskan|bantu|ajari|kasih tahu|beritahu)\b",
]

_COMPLIMENT_PATTERNS = [
    r"\b(kamu (cantik|ganteng|pintar|baik|keren|lucu|manis|hebat))\b",
    r"\b(aku suka kamu|aku sayang kamu|kamu terbaik|kamu sempurna)\b",
    r"\b(bagus banget|keren banget|mantap banget|luar biasa)\b",
]

_COMPLAINT_PATTERNS = [
    r"\b(kenapa kamu|kamu kok|kamu tuh|kamu sih)\b",
    r"\b(tidak suka|tidak senang|tidak puas|mengecewakan)\b",
]

_EMOTIONAL_PATTERNS = [
    r"\b(aku (sedih|senang|marah|takut|cemas|galau|bingung|kecewa|bahagia))\b",
    r"\b(lagi (sedih|senang|marah|takut|cemas|galau|bingung|kecewa|bahagia))\b",
    r"\b(curhat|cerita|dengerin aku|mau ngomong)\b",
]

_JOKE_PATTERNS = [
    r"\b(haha|wkwk|hehe|xixi|lol|ngakak|lucu banget|bercanda|becanda|joke)\b",
    r"\b(tebak|teka-teki|lelucon)\b",
]

# Entitas sederhana
_TIME_WORDS = {
    "pagi", "siang", "sore", "malam", "hari ini", "kemarin", "besok",
    "minggu ini", "bulan ini", "tahun ini", "sekarang", "nanti", "tadi",
    "senin", "selasa", "rabu", "kamis", "jumat", "sabtu", "minggu",
}

_TOPIC_WORDS = {
    "sekolah", "kuliah", "kerja", "kantor", "rumah", "keluarga", "teman",
    "pacar", "game", "musik", "film", "anime", "buku", "makanan", "olahraga",
    "teknologi", "coding", "programming", "ai", "robot", "masa depan",
}


class TextAnalyzer:
    """
    NLP pipeline untuk menganalisis teks input pengguna.
    Ringan, tidak butuh model ML eksternal.
    """

    def __init__(self):
        self._compile_patterns()

    def _compile_patterns(self):
        """Pre-compile regex patterns untuk performa."""
        self._greeting_re  = [re.compile(p, re.IGNORECASE) for p in _GREETING_PATTERNS]
        self._farewell_re  = [re.compile(p, re.IGNORECASE) for p in _FAREWELL_PATTERNS]
        self._question_re  = [re.compile(p, re.IGNORECASE) for p in _QUESTION_PATTERNS]
        self._request_re   = [re.compile(p, re.IGNORECASE) for p in _REQUEST_PATTERNS]
        self._compliment_re= [re.compile(p, re.IGNORECASE) for p in _COMPLIMENT_PATTERNS]
        self._complaint_re = [re.compile(p, re.IGNORECASE) for p in _COMPLAINT_PATTERNS]
        self._emotional_re = [re.compile(p, re.IGNORECASE) for p in _EMOTIONAL_PATTERNS]
        self._joke_re      = [re.compile(p, re.IGNORECASE) for p in _JOKE_PATTERNS]

    # ── Public API ──────────────────────────────────────────────────────────

    def analyze(self, text: str) -> NLPResult:
        """Analisis lengkap satu teks."""
        cleaned   = self._clean(text)
        tokens    = self._tokenize(cleaned)
        intent    = self._detect_intent(cleaned, tokens)
        sentiment, score = self._detect_sentiment(tokens)
        entities  = self._extract_entities(cleaned, tokens)
        keywords  = self._extract_keywords(tokens)
        is_q      = self._is_question(cleaned)
        hint      = self._build_context_hint(intent, sentiment, entities)

        return NLPResult(
            original_text  = text,
            cleaned_text   = cleaned,
            intent         = intent,
            sentiment      = sentiment,
            sentiment_score= score,
            entities       = entities,
            keywords       = keywords,
            is_question    = is_q,
            context_hint   = hint,
        )

    # ── Private helpers ─────────────────────────────────────────────────────

    def _clean(self, text: str) -> str:
        """Normalisasi teks: lowercase, hapus karakter aneh."""
        text = text.strip()
        # Hapus URL
        text = re.sub(r"https?://\S+", "", text)
        # Normalisasi spasi
        text = re.sub(r"\s+", " ", text)
        return text

    def _tokenize(self, text: str) -> List[str]:
        """Tokenisasi sederhana."""
        words = re.findall(r"\b\w+\b", text.lower())
        return words

    def _detect_intent(self, text: str, tokens: List[str]) -> Intent:
        """Deteksi intent berdasarkan pola regex."""
        checks: List[Tuple[Intent, List]] = [
            (Intent.GREETING,   self._greeting_re),
            (Intent.FAREWELL,   self._farewell_re),
            (Intent.COMPLIMENT, self._compliment_re),
            (Intent.COMPLAINT,  self._complaint_re),
            (Intent.EMOTIONAL,  self._emotional_re),
            (Intent.JOKE,       self._joke_re),
            (Intent.REQUEST,    self._request_re),
            (Intent.QUESTION,   self._question_re),
        ]
        for intent, patterns in checks:
            for pat in patterns:
                if pat.search(text):
                    return intent
        return Intent.STATEMENT

    def _detect_sentiment(self, tokens: List[str]) -> Tuple[Sentiment, float]:
        """Hitung skor sentimen dari kata-kata positif/negatif."""
        pos = sum(1 for t in tokens if t in _POSITIVE_WORDS)
        neg = sum(1 for t in tokens if t in _NEGATIVE_WORDS)

        # Cek negasi sederhana: "tidak bagus" → negatif
        text_joined = " ".join(tokens)
        negation_hits = len(re.findall(r"\b(tidak|bukan|jangan|ga|gak|nggak)\s+\w+", text_joined))
        # Setiap negasi flip satu kata positif
        pos = max(0, pos - negation_hits)
        neg += negation_hits

        total = pos + neg
        if total == 0:
            return Sentiment.NEUTRAL, 0.0

        score = (pos - neg) / total  # -1.0 to +1.0
        if score > 0.1:
            return Sentiment.POSITIVE, round(score, 2)
        elif score < -0.1:
            return Sentiment.NEGATIVE, round(score, 2)
        return Sentiment.NEUTRAL, round(score, 2)

    def _extract_entities(self, text: str, tokens: List[str]) -> List[Entity]:
        """Ekstrak entitas sederhana: waktu, topik, angka."""
        entities: List[Entity] = []

        # Waktu
        for tw in _TIME_WORDS:
            if tw in text.lower():
                entities.append(Entity(label="TIME", value=tw))
                break  # ambil satu saja

        # Topik
        for topic in _TOPIC_WORDS:
            if topic in text.lower():
                entities.append(Entity(label="TOPIC", value=topic))

        # Angka
        numbers = re.findall(r"\b\d+\b", text)
        for num in numbers[:2]:
            entities.append(Entity(label="NUMBER", value=num))

        return entities

    def _extract_keywords(self, tokens: List[str]) -> List[str]:
        """Ambil kata-kata penting (bukan stopword)."""
        stopwords = {
            "aku", "kamu", "dia", "kita", "kami", "mereka", "saya", "anda",
            "yang", "dan", "atau", "tapi", "karena", "jadi", "sudah", "akan",
            "bisa", "mau", "ada", "tidak", "ya", "iya", "oh", "ah", "eh",
            "di", "ke", "dari", "untuk", "dengan", "pada", "ini", "itu",
            "juga", "lagi", "masih", "sudah", "belum", "pernah", "selalu",
            "sangat", "banget", "sekali", "saja", "aja", "dong", "deh", "sih",
        }
        keywords = [t for t in tokens if t not in stopwords and len(t) > 2]
        # Deduplicate sambil jaga urutan
        seen = set()
        result = []
        for kw in keywords:
            if kw not in seen:
                seen.add(kw)
                result.append(kw)
        return result[:8]

    def _is_question(self, text: str) -> bool:
        return bool(
            text.strip().endswith("?")
            or re.search(r"\b(apa|siapa|dimana|kapan|kenapa|mengapa|bagaimana|gimana|berapa)\b",
                         text, re.IGNORECASE)
        )

    def _build_context_hint(
        self,
        intent: Intent,
        sentiment: Sentiment,
        entities: List[Entity],
    ) -> str:
        """Buat hint konteks untuk AI."""
        hints = {
            Intent.GREETING:   "Balas dengan salam yang hangat dan antusias.",
            Intent.FAREWELL:   "Ucapkan selamat tinggal dengan hangat, tunjukkan kamu akan merindukan.",
            Intent.QUESTION:   "Jawab pertanyaan dengan jelas dan informatif sesuai karaktermu.",
            Intent.COMPLIMENT: "Terima pujian dengan rendah hati dan balas dengan hangat.",
            Intent.COMPLAINT:  "Dengarkan keluhan dengan empati, minta maaf jika perlu.",
            Intent.REQUEST:    "Penuhi permintaan dengan senang hati sesuai kemampuanmu.",
            Intent.EMOTIONAL:  "Tunjukkan empati mendalam, dengarkan dan validasi perasaan mereka.",
            Intent.JOKE:       "Ikuti suasana bercanda, balas dengan humor yang sesuai karaktermu.",
            Intent.STATEMENT:  "Tanggapi pernyataan dengan natural dan tunjukkan ketertarikan.",
            Intent.UNKNOWN:    "Tanggapi dengan natural.",
        }
        base = hints.get(intent, "")

        if sentiment == Sentiment.NEGATIVE:
            base += " Pengguna tampak sedang tidak baik, tunjukkan kepedulian ekstra."
        elif sentiment == Sentiment.POSITIVE:
            base += " Pengguna dalam suasana positif, ikuti energinya."

        topics = [e.value for e in entities if e.label == "TOPIC"]
        if topics:
            base += f" Topik yang dibahas: {', '.join(topics)}."

        return base
