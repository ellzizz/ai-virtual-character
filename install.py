"""
Script instalasi otomatis untuk AI Virtual Character
Jalankan: python install.py
"""
import subprocess
import sys
import os


def run(cmd, label=""):
    print(f"\n{'─'*50}")
    print(f"📦 {label or cmd}")
    print(f"{'─'*50}")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install"] + cmd.split(),
        capture_output=False
    )
    return result.returncode == 0


def check_import(module, label=None):
    try:
        __import__(module)
        print(f"  ✅ {label or module}")
        return True
    except ImportError:
        print(f"  ❌ {label or module} - tidak tersedia")
        return False


print("=" * 55)
print("  🎭 AI Virtual Character - Installer")
print("=" * 55)

# ── Wajib ────────────────────────────────────────────────
print("\n[1/4] Menginstall package wajib...")
run("colorama python-dotenv", "colorama + python-dotenv")

# ── AI Backend ───────────────────────────────────────────
print("\n[2/4] Menginstall AI backend...")
run("openai", "openai")

# ── TTS ──────────────────────────────────────────────────
print("\n[3/4] Menginstall Text-to-Speech...")
run("pyttsx3", "pyttsx3 (TTS offline)")
run("edge-tts", "edge-tts (TTS online, kualitas terbaik)")

# ── STT ──────────────────────────────────────────────────
print("\n[4/4] Menginstall Speech-to-Text...")
run("SpeechRecognition", "SpeechRecognition")

# Coba pyaudio dengan berbagai cara
pyaudio_ok = False
print("\n  Mencoba install pyaudio...")

# Cara 1: langsung
r = subprocess.run(
    [sys.executable, "-m", "pip", "install", "pyaudio"],
    capture_output=True, text=True
)
if r.returncode == 0:
    pyaudio_ok = True
    print("  ✅ pyaudio berhasil diinstall")
else:
    # Cara 2: sounddevice sebagai alternatif
    print("  ⚠️  pyaudio gagal (butuh Visual C++ Build Tools)")
    print("  🔄 Mencoba sounddevice sebagai alternatif...")
    r2 = subprocess.run(
        [sys.executable, "-m", "pip", "install", "sounddevice", "soundfile", "numpy"],
        capture_output=True, text=True
    )
    if r2.returncode == 0:
        print("  ✅ sounddevice berhasil (alternatif pyaudio)")
        pyaudio_ok = True
    else:
        print("  ❌ sounddevice juga gagal")

# ── Ringkasan ─────────────────────────────────────────────
print("\n" + "=" * 55)
print("  📊 Hasil Instalasi")
print("=" * 55)

check_import("colorama", "colorama (warna terminal)")
check_import("dotenv", "python-dotenv (env vars)")
check_import("openai", "openai (AI backend)")
check_import("pyttsx3", "pyttsx3 (TTS offline)")
check_import("edge_tts", "edge-tts (TTS online)")
check_import("speech_recognition", "SpeechRecognition (STT)")

has_audio = False
if check_import("pyaudio", "pyaudio (mikrofon)"):
    has_audio = True
elif check_import("sounddevice", "sounddevice (mikrofon alternatif)"):
    has_audio = True

print("\n" + "─" * 55)
print("  🎯 Fitur yang tersedia:")
print(f"  {'✅' if True else '❌'} Chat teks dengan karakter AI")
print(f"  {'✅' if check_import('pyttsx3') or check_import('edge_tts') else '❌'} Text-to-Speech (jawaban bersuara)")
print(f"  {'✅' if has_audio else '⚠️ '} Input suara via mikrofon")

if not has_audio:
    print("\n  ⚠️  Untuk input suara, install Visual C++ Build Tools:")
    print("     https://visualstudio.microsoft.com/visual-cpp-build-tools/")
    print("     Lalu jalankan: python -m pip install pyaudio")

print("\n  ✅ Siap dijalankan: python main.py")
print("=" * 55)
