"""
start_subtitle.py — jalankan subtitle server standalone
Gunakan ini kalau mau test OBS tanpa elvira_vtube.py

Jalankan: python start_subtitle.py
Lalu buka: http://localhost:7860/test
"""
import elvira_subtitle_server as sub
import time

sub.start(port=7860)

print("Server jalan di http://localhost:7860")
print("Test page: http://localhost:7860/test")
print("Tekan Ctrl+C untuk stop\n")

# Demo otomatis — kirim teks tiap beberapa detik
demo_lines = [
    "hei, aku Elvira!",
    "wkwk iya bener juga sih",
    "hmm sebenernya aku juga ga terlalu yakin...",
    "eh tapi seru juga tuh idenya!",
    "",
]

try:
    while True:
        for line in demo_lines:
            if line:
                sub.set_line(line)
                print(f"[SUB] {line}")
            else:
                sub.clear()
                print("[SUB] (clear)")
            time.sleep(3)
except KeyboardInterrupt:
    print("\nStop.")
