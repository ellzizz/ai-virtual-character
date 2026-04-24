"""
Contoh penggunaan CharacterEngine secara programatik (tanpa CLI)
Cocok untuk integrasi ke aplikasi lain.
"""
from ai_virtual_character import CharacterEngine, BackendType, TTSBackend, PRESET_CHARACTERS


def demo_basic():
    """Demo percakapan dasar dengan karakter Sakura."""
    print("=" * 50)
    print("Demo: Percakapan Dasar")
    print("=" * 50)

    # Gunakan karakter preset
    personality = PRESET_CHARACTERS["sakura"]

    # Inisialisasi engine (mode demo, tanpa API)
    engine = CharacterEngine(
        personality=personality,
        ai_backend=BackendType.MOCK,
        tts_backend=TTSBackend.DISABLED,
    )

    # Percakapan
    conversations = [
        "Halo Sakura!",
        "Apa yang kamu suka lakukan?",
        "Terima kasih sudah ngobrol!",
    ]

    for user_msg in conversations:
        print(f"\nKamu: {user_msg}")
        response = engine.chat(user_msg)
        status = engine.get_status()
        print(f"{personality.name} {status['emotion_emoji']}: {response}")

    # Lihat status akhir
    print("\n--- Status Akhir ---")
    status = engine.get_status()
    for key, val in status.items():
        print(f"  {key}: {val}")


def demo_openai():
    """Demo dengan OpenAI (butuh OPENAI_API_KEY)."""
    import os
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  Set OPENAI_API_KEY terlebih dahulu!")
        return

    print("=" * 50)
    print("Demo: OpenAI Backend")
    print("=" * 50)

    from ai_virtual_character import Personality

    # Buat karakter custom
    custom_char = Personality(
        name="Aria",
        age=20,
        gender="perempuan",
        backstory="Asisten virtual yang cerdas dan selalu ingin tahu.",
        traits=["cerdas", "penasaran", "humoris", "supportif"],
        speech_style="cerdas tapi tetap santai",
    )

    engine = CharacterEngine(
        personality=custom_char,
        ai_backend=BackendType.OPENAI,
        ai_model="gpt-4o-mini",
    )

    print(f"\nKamu: Halo Aria! Ceritakan tentang dirimu.")
    response = engine.chat("Halo Aria! Ceritakan tentang dirimu.")
    print(f"Aria: {response}")


def demo_stream():
    """Demo streaming response."""
    print("=" * 50)
    print("Demo: Streaming Response")
    print("=" * 50)

    personality = PRESET_CHARACTERS["ryo"]
    engine = CharacterEngine(
        personality=personality,
        ai_backend=BackendType.MOCK,
    )

    user_msg = "Halo Ryo, apa kabar?"
    print(f"\nKamu: {user_msg}")
    print(f"Ryo: ", end="", flush=True)

    for chunk in engine.chat_stream(user_msg):
        print(chunk, end="", flush=True)
    print()


if __name__ == "__main__":
    demo_basic()
    print("\n")
    demo_stream()
