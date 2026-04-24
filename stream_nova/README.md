# Nova Stream AI

AI VTuber companion untuk live streaming di YouTube, TikTok, dan Twitch.
Nova membaca chat penonton secara real-time, membalas dengan AI, menyebut nama viewer, dan mengucapkan semua responnya lewat Text-to-Speech.

```
Chat Viewer → Platform API → Nova AI (streaming) → TTS Suara + OBS Overlay
```

---

## Daftar Isi

1. [Fitur](#fitur)
2. [Kebutuhan Sistem](#kebutuhan-sistem)
3. [Instalasi](#instalasi)
4. [Konfigurasi .env](#konfigurasi-env)
5. [Cara Menjalankan](#cara-menjalankan)
6. [Setup Per Platform](#setup-per-platform)
7. [Setup OBS Overlay](#setup-obs-overlay)
8. [Kustomisasi Nova](#kustomisasi-nova)
9. [Struktur Project](#struktur-project)
10. [Troubleshooting](#troubleshooting)

---

## Fitur

| Fitur | Keterangan |
|-------|------------|
| AI Streaming | Respons real-time token per token, tidak ada delay loading |
| Text-to-Speech | Semua ucapan Nova disuarakan otomatis (offline atau online) |
| Sebut Nama Viewer | Nova menyebut username secara natural sesuai mood |
| OBS Overlay | Bubble chat muncul di layar stream, siap pakai |
| Multi-platform | YouTube Live, TikTok Live, Twitch, atau mode lokal |
| Cooldown Filter | Atur jeda antar respons agar Nova tidak spam |
| Memori Percakapan | Nova ingat konteks sampai 40 pesan terakhir |
| Kepribadian Tetap | Nova tidak keluar karakter meski topik berubah |

---

## Kebutuhan Sistem

- Python 3.10 atau lebih baru (direkomendasikan 3.11/3.12)
- Koneksi internet (untuk AI dan TTS online)
- Windows 10/11, macOS, atau Linux
- OBS Studio (opsional, untuk overlay)
- Akun OpenRouter (gratis) untuk API key

---

## Instalasi

### Langkah 1 — Clone atau download project

Pastikan kamu sudah punya folder project ini di komputer.

### Langkah 2 — Install Python

Download Python dari https://python.org/downloads

Saat install di Windows, centang **"Add Python to PATH"**.

Verifikasi instalasi:
```
python --version
```

### Langkah 3 — Install dependencies core

Buka terminal / PowerShell di folder project, lalu jalankan:

```
python -m pip install -r stream_nova/requirements.txt
```

Atau install manual satu per satu:

```
python -m pip install openai python-dotenv colorama pyttsx3 edge-tts
```

### Langkah 4 — Install library platform yang kamu pakai

Pilih sesuai platform streaming kamu:

**YouTube Live:**
```
python -m pip install pytchat
```

**TikTok Live:**
```
python -m pip install TikTokLive
```

**Twitch:**
```
python -m pip install twitchio
```

Atau install semua sekaligus dengan installer otomatis:
```
python stream_nova/install_platforms.py
```

---

## Konfigurasi .env

Buat file `.env` di folder root project (sejajar dengan folder `stream_nova`).

Isi file `.env`:
```
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_MODEL=openai/gpt-oss-120b:free
```

**Cara dapat API key OpenRouter:**

1. Buka https://openrouter.ai
2. Klik Sign Up, daftar gratis
3. Masuk ke dashboard, klik **Keys**
4. Klik **Create Key**, copy key yang muncul
5. Paste ke `.env` di bagian `OPENROUTER_API_KEY=`

**Model gratis yang bisa dipakai di OpenRouter:**
- `openai/gpt-oss-120b:free` (direkomendasikan, cepat)
- `meta-llama/llama-3.1-8b-instruct:free`
- `google/gemma-3-27b-it:free`
- `mistralai/mistral-7b-instruct:free`

Lihat daftar lengkap model gratis di https://openrouter.ai/models?q=free

---

## Cara Menjalankan

Buka terminal baru (penting: terminal yang bersih, bukan yang masih ada proses lain).

Masuk ke folder project:
```
cd C:\Users\NamaKamu\Downloads\nama-folder-project
```

Jalankan Nova:
```
python stream_nova/main.py
```

Setup wizard akan muncul dan menanyakan:
1. Platform streaming (Local / YouTube / TikTok / Twitch)
2. Apakah mau aktifkan OBS overlay
3. Cooldown antar respons (detik)

---

## Setup Per Platform

### Mode Local (Testing)

Pilih opsi **[1] Local / Testing** saat setup wizard.

Masukkan nama kamu, lalu langsung bisa ngobrol dengan Nova di terminal.
Cocok untuk testing sebelum live streaming.

Ketik `/quit` untuk keluar.

---

### YouTube Live

**Yang dibutuhkan:** Video ID dari live stream kamu.

**Langkah-langkah:**

1. Mulai live stream di YouTube Studio
2. Buka halaman live stream kamu di browser
3. Lihat URL di address bar, contoh:
   ```
   https://www.youtube.com/watch?v=dQw4w9WgXcQ
   ```
   Video ID-nya adalah bagian setelah `?v=` yaitu: `dQw4w9WgXcQ`
4. Jalankan Nova, pilih **[2] YouTube Live**
5. Masukkan Video ID tersebut

**Catatan:**
- Stream harus sudah live sebelum menjalankan Nova
- pytchat membaca chat publik, tidak butuh login
- Jika stream baru mulai, tunggu beberapa detik sampai chat terhubung

---

### TikTok Live

**Yang dibutuhkan:** Username TikTok kamu (tanpa @).

**Langkah-langkah:**

1. Mulai live di aplikasi TikTok di HP kamu
2. Jalankan Nova di komputer, pilih **[3] TikTok Live**
3. Masukkan username TikTok kamu, contoh: `namaakun` (tanpa @)
4. Nova akan otomatis terhubung ke live kamu

**Catatan:**
- Akun TikTok harus sudah punya akses live (minimal 1000 followers atau sudah diverifikasi)
- Kamu harus sedang live saat menjalankan Nova
- Jika koneksi gagal, coba restart Nova dan pastikan masih live

---

### Twitch

**Yang dibutuhkan:** Nama channel dan OAuth token.

**Langkah-langkah mendapat OAuth token:**

1. Buka https://twitchapps.com/tmi/ di browser
2. Klik **Connect** dan login dengan akun Twitch kamu
3. Copy token yang muncul, formatnya: `oauth:xxxxxxxxxxxxxxxxxxxxxxxxxx`

**Menjalankan Nova:**

1. Mulai stream di Twitch
2. Jalankan Nova, pilih **[4] Twitch**
3. Masukkan nama channel kamu (tanpa #), contoh: `namastreamer`
4. Masukkan OAuth token yang sudah dicopy

**Catatan:**
- Token OAuth bersifat pribadi, jangan dibagikan ke siapapun
- Token tidak expired kecuali kamu revoke secara manual
- Nova akan muncul sebagai bot di chat dengan nama akun kamu

---

## Setup OBS Overlay

Overlay menampilkan bubble chat Nova di layar stream kamu secara real-time.

**Langkah-langkah:**

1. Jalankan Nova dan pilih **Y** saat ditanya aktifkan overlay
2. Buka OBS Studio
3. Di panel **Sources**, klik tombol **+**
4. Pilih **Browser**
5. Beri nama, contoh: `Nova Overlay`
6. Isi pengaturan:
   - URL: `http://localhost:7860`
   - Width: `720`
   - Height: `300`
   - Centang **Shutdown source when not visible**
   - Centang **Refresh browser when scene becomes active**
7. Klik OK
8. Posisikan overlay di bagian bawah layar stream

**Tampilan overlay:**
- Bubble kecil di atas menampilkan chat viewer (dengan badge platform)
- Bubble besar di bawah menampilkan respons Nova
- Animasi titik-titik muncul saat Nova sedang "mengetik"
- Overlay otomatis hilang setelah 12 detik

**Tips OBS:**
- Klik kanan source overlay, pilih **Filters**
- Tambahkan filter **Chroma Key** jika background tidak transparan
- Atur **Transform** untuk resize dan reposisi

---

## Kustomisasi Nova

### Ubah kepribadian

Buka file `stream_nova/nova_core.py`, cari bagian `SYSTEM_PROMPT` di baris atas.

Kamu bisa ubah:
- Nama karakter (ganti semua `Nova` dengan nama lain)
- Kepribadian dan sifat
- Gaya bicara
- Topik yang dikuasai
- Cara menyebut nama viewer

### Ubah suara TTS

**pyttsx3 (offline):**

Buka `nova_core.py`, cari bagian `_init` di class `TTSEngine`.
Ubah kata kunci pencarian suara di baris:
```python
if any(k in n for k in ["zira", "hazel", "female", "indonesia"]):
```
Ganti dengan nama suara yang kamu mau. Untuk lihat daftar suara yang tersedia:
```python
import pyttsx3
e = pyttsx3.init()
for v in e.getProperty('voices'):
    print(v.name, v.id)
```

**edge-tts (online):**

Ganti `id-ID-GadisNeural` dengan suara lain. Daftar suara Indonesia:
- `id-ID-GadisNeural` — perempuan, natural
- `id-ID-ArdiNeural` — laki-laki, natural

Untuk lihat semua suara yang tersedia:
```
python -m edge_tts --list-voices
```

### Ubah tampilan overlay

Buka `stream_nova/overlay_server.py`, cari bagian `HTML_OVERLAY`.
Di dalamnya ada CSS yang bisa kamu edit bebas:
- Warna bubble: cari `#7c83fd` dan `#c084fc`
- Ukuran font: cari `font-size`
- Durasi tampil: cari `12000` (dalam milidetik)
- Posisi: edit bagian `body` CSS

### Ubah cooldown

Saat setup wizard, masukkan angka detik yang kamu mau.
- Cooldown rendah (3-5 detik): Nova lebih aktif, cocok untuk chat sepi
- Cooldown tinggi (10-15 detik): Nova lebih selektif, cocok untuk chat ramai

---

## Struktur Project

```
stream_nova/
├── main.py               Entry point, setup wizard, loop utama
├── nova_core.py          AI engine, TTS engine, karakter Nova
├── chat_readers.py       Reader untuk YouTube, TikTok, Twitch, Local
├── overlay_server.py     Web server overlay untuk OBS
├── requirements.txt      Daftar dependencies
├── install_platforms.py  Script install otomatis
└── README.md             Dokumentasi ini
```

---

## Troubleshooting

### Nova tidak merespons chat

- Pastikan stream sudah live sebelum menjalankan Nova
- Cek koneksi internet
- Lihat pesan error di terminal
- Coba mode Local dulu untuk test apakah AI berjalan

### Error: OPENROUTER_API_KEY tidak ditemukan

- Pastikan file `.env` ada di folder root project (bukan di dalam `stream_nova/`)
- Pastikan isi `.env` benar, tidak ada spasi di sekitar tanda `=`
- Coba jalankan dari folder root: `python stream_nova/main.py`

### TTS tidak bersuara

- Pastikan volume komputer tidak mute
- Coba test TTS manual:
  ```python
  import pyttsx3
  e = pyttsx3.init()
  e.say("Halo ini test suara")
  e.runAndWait()
  ```
- Jika pyttsx3 gagal, Nova otomatis coba edge-tts (butuh internet)

### YouTube: chat tidak terbaca

- Pastikan Video ID benar (hanya bagian setelah `?v=`)
- Pastikan stream sudah live dan chat publik diaktifkan
- pytchat tidak bisa baca chat stream yang sudah selesai

### TikTok: gagal terhubung

- Pastikan kamu sedang live saat menjalankan Nova
- Pastikan username benar (tanpa @)
- TikTok kadang memblokir koneksi dari IP tertentu, coba gunakan VPN

### Twitch: bot tidak muncul di chat

- Pastikan OAuth token benar dan diawali `oauth:`
- Pastikan nama channel benar (huruf kecil semua)
- Token bisa expired jika sudah lama tidak dipakai, generate ulang di twitchapps.com/tmi/

### Overlay tidak muncul di OBS

- Pastikan Nova sudah berjalan dan overlay aktif (ada pesan `Overlay: http://localhost:7860`)
- Buka `http://localhost:7860` di browser dulu untuk test
- Pastikan tidak ada aplikasi lain yang pakai port 7860
- Di OBS, klik kanan source → Refresh

### pip tidak dikenali

Di Windows, gunakan:
```
python -m pip install nama-package
```
Bukan `pip install nama-package`.

### Error saat install pyaudio

pyaudio butuh Visual C++ Build Tools. Gunakan sounddevice sebagai alternatif:
```
python -m pip install sounddevice soundfile numpy
```
