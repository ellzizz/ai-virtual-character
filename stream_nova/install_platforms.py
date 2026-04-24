"""
Install dependencies platform streaming
Jalankan: python stream_nova/install_platforms.py
"""
import subprocess, sys

def pip(*args):
    subprocess.run([sys.executable, "-m", "pip", "install", *args])

print("=" * 52)
print("  Nova Stream — Install Platform Dependencies")
print("=" * 52)

print("\n[1/4] Core (wajib)...")
pip("openai", "colorama", "python-dotenv", "pyttsx3", "edge-tts")

print("\n[2/4] YouTube Live...")
pip("pytchat")

print("\n[3/4] TikTok Live...")
pip("TikTokLive")

print("\n[4/4] Twitch...")
pip("twitchio")

print("\n✅ Selesai! Jalankan: python stream_nova/main.py")
