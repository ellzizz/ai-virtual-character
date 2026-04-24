# ✦ Elvira AI — AI Virtual Character Project

Project Python untuk membuat karakter virtual AI yang bisa:
- **Ngobrol** dengan gaya bahasa natural kayak temen deket
- **Berbicara** via Text-to-Speech (suara Indonesia)
- **Bergerak** di VTube Studio (ekspresi + lip sync)
- **Subtitle OBS** otomatis sinkron dengan suara
- **UI Visual** dengan gambar karakter animasi

---

## 📦 File Utama

| File | Deskripsi | Untuk Apa |
|------|-----------|-----------|
| **`elvira_vtube.py`** | Elvira + VTube Studio + OBS Subtitle | VTuber lengkap dengan subtitle |
| **`elvira_visual.py`** | UI visual dengan gambar karakter | Chat dengan tampilan GUI |
| **`start_subtitle.py`** | Server subtitle standalone | Test subtitle OBS tanpa Elvira |
| **`elvira_subtitle_server.py`** | Backend subtitle server | Dipakai otomatis oleh file lain |

---

## 🚀 Quick Start

### 1. Install Python

Download dari https://python.org/downloads (minimal Python 3.10)

**Windows:** Centang **"Add Python to PATH"** saat install.

Verifikasi:
```bash
python --version
```

### 2. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

**Minimal yang wajib:**
```bash
python -m pip install openai python-dotenv colorama Pillow edge-tts websockets
```

### 3. Setup API Key

Buat file `.env` di folder root:

```
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_MODEL=openai/gpt-oss-120b:free
```

**Cara dapat API key gratis:**
1. Buka https://openrouter.ai
2. Sign Up (gratis)
3. Dashboard → Keys → Create Key
4. Copy key, paste ke `.env`

### 4. Siapkan Gambar Karakter

Taruh gambar karakter kamu dengan nama `ai.jpg` di folder root.
- Format: JPG/PNG
- Ukuran: bebas (akan di-crop otomatis jadi lingkaran)

### 5. Jalankan

**UI Visual (tanpa VTube Studio):**
```bash
python elvira_visual.py
```

**VTube Studio + OBS Subtitle:**
```bash
python elvira_vtube.py
```

---

## 📖 Tutorial Lengkap

### A. elvira_visual.py — UI Visual

**Untuk apa:** Chat dengan Elvira di aplikasi GUI, gambar karakter animasi.

**Fitur:**
- Layout split: kiri karakter, kanan chat
- Gambar `ai.jpg` otomatis crop lingkaran + grayscale
- Animasi floating, partikel, sound wave
- Subtitle real-time di bawah karakter
- Fullscreen responsive
- Input placeholder yang hilang saat diklik

**Cara pakai:**
1. Pastikan `ai.jpg` ada di folder root
2. Jalankan: `python elvira_visual.py`
3. Masukkan nama kamu
4. Ngobrol — Elvira akan:
   - Jawab dengan gaya bahasa santai kayak temen
   - Ucapkan jawaban via TTS (suara Indonesia)
   - Gambar beranimasi saat bicara
   - Subtitle muncul di bawah gambar

**Shortcut:**
- `Enter` — kirim pesan
- `Ctrl+L` — hapus chat history

---

### B. elvira_vtube.py — VTube Studio + OBS

**Untuk apa:** VTuber lengkap dengan karakter bergerak + subtitle OBS.

**Setup VTube Studio:**

1. **Aktifkan Plugin API:**
   ```
   VTube Studio → Settings (⚙️) → Plugins
   → Centang "Allow Plugins"
   → Port: 8001
   ```

2. **Buat Expressions:**
   ```
   VTube Studio → Expressions → New Expression
   Buat dengan nama:
   - Elvira_Happy
   - Elvira_Excited
   - Elvira_Sad
   - Elvira_Angry
   - Elvira_Surprised
   - Elvira_Thinking
   - Elvira_Neutral
   ```

3. **Buat Hotkeys (opsional):**
   ```
   VTube Studio → Hotkeys → New Hotkey
   - Elvira_Nod (angguk)
   - Elvira_Wave (lambaikan tangan)
   - Elvira_Jump (loncat)
   - Elvira_Idle (idle animation)
   ```

**Setup OBS Subtitle:**

1. **Tambah VTube Studio ke OBS:**
   - Install plugin **OBS Spout2** dari https://github.com/Off-World-Live/obs-spout2-plugin/releases
   - OBS → Sources → `+` → **Spout2 Capture**
   - SpoutSenders: pilih **VTubeStudio**
   - Composite Mode: **Premultiplied Alpha**

2. **Tambah Subtitle:**
   - OBS → Sources → `+` → **Browser**
   - URL: `http://localhost:7860`
   - Width: `1920`, Height: `1080`
   - Centang **"Shutdown source when not visible"**

**Cara pakai:**
1. Buka VTube Studio, load model
2. Jalankan: `python elvira_vtube.py`
3. Klik **ALLOW** di popup VTube Studio
4. Masukkan nama kamu
5. Ngobrol — Elvira akan:
   - Ganti ekspresi sesuai emosi
   - Lip sync saat berbicara
   - Subtitle muncul di OBS per kalimat
   - Subtitle berganti otomatis sinkron dengan suara

**Perintah:**
- `/vts` — lihat daftar hotkey & expression
- `/reconnect` — reconnect ke VTube Studio
- `/quit` — keluar

**Jika nama expression berbeda:**
Edit `VTS_EXPRESSIONS` di `elvira_vtube.py`, sesuaikan dengan nama di model kamu.

---

### C. start_subtitle.py — Test Subtitle OBS

**Untuk apa:** Test subtitle OBS tanpa perlu jalankan Elvira.

**Cara pakai:**
1. Jalankan: `python start_subtitle.py`
2. Buka browser: `http://localhost:7860/test`
3. Klik tombol test — subtitle akan muncul
4. Di OBS, tambah Browser Source dengan URL `http://localhost:7860`

**Demo otomatis:**
Script akan kirim teks demo tiap 3 detik. Cocok untuk test tampilan subtitle di OBS.

---

## 🎨 Kustomisasi

### Ganti Nama Karakter

Edit di file `elvira_vtube.py` atau `elvira_visual.py`:
```python
CHARACTER_NAME = "NamaKamu"
```

### Ganti Suara TTS

Lihat daftar suara Indonesia:
```bash
python -c "import asyncio, edge_tts; asyncio.run(edge_tts.list_voices())" | findstr "id-ID"
```

Edit di file, ganti `id-ID-GadisNeural` dengan suara pilihan kamu:
```python
comm = edge_tts.Communicate(text, "id-ID-ArdiNeural")  # suara laki-laki
```

### Ubah Gaya Bahasa

Edit `SYSTEM_PROMPT` di file untuk ubah kepribadian Elvira.

### Kustomisasi Subtitle OBS

Edit `elvira_subtitle_server.py` bagian CSS:
- Ukuran font: ubah `font-size:23px`
- Warna teks: ubah `color:#f0e6ff`
- Warna background: ubah `background:rgba(12,4,28,0.88)`
- Warna border: ubah `border:1px solid rgba(192,132,252,0.6)`

---

## 🔧 Troubleshooting

### Python tidak ditemukan
**Windows:** Gunakan `python -m pip install ...` bukan `pip install ...`

### API key tidak ditemukan
- Pastikan file `.env` ada di folder root
- Pastikan tidak ada spasi di sekitar `=`
- API key harus diawali `sk-or-v1-`

### TTS tidak bersuara
- Cek volume tidak mute
- Install edge-tts: `python -m pip install edge-tts`
- Butuh internet untuk edge-tts

### VTube Studio tidak terhubung
- Pastikan VTube Studio sudah buka
- Settings → Plugins → Allow Plugins harus dicentang
- Port harus 8001
- Coba `/reconnect` di terminal

### Subtitle tidak muncul di OBS
- Pastikan `elvira_vtube.py` atau `start_subtitle.py` sudah jalan
- Cek terminal ada tulisan `🌐 Subtitle OBS : http://localhost:7860`
- Buka `http://localhost:7860/test` di browser dulu untuk test
- Di OBS, klik kanan Browser Source → **Refresh**
- Pastikan Width: 1920, Height: 1080

### Gambar tidak muncul di elvira_visual.py
- Pastikan file `ai.jpg` ada di folder root
- Format harus JPG atau PNG
- Install Pillow: `python -m pip install Pillow`

---

## 📁 Struktur Project

```
.
├── elvira_vtube.py              # VTube Studio + OBS subtitle
├── elvira_visual.py             # UI visual dengan gambar
├── elvira_subtitle_server.py    # Backend subtitle server
├── start_subtitle.py            # Test subtitle standalone
├── ai.jpg                       # Gambar karakter (taruh di sini)
├── .env                         # API key (buat sendiri)
├── requirements.txt             # Dependencies
│
├── TUTORIAL_VTUBE.md            # Tutorial VTube Studio lengkap
├── TUTORIAL_OBS_SUBTITLE.md     # Tutorial OBS subtitle lengkap
│
├── nova_chat.py                 # Versi lama (terminal only)
├── nova_vtube.py                # Versi lama (nama Nova)
│
├── stream_nova/                 # Streaming platform (opsional)
└── ai_virtual_character/        # Versi lengkap NLP (opsional)
```

---

## 🎯 Pilih Mana?

| Kebutuhan | Pakai File Ini |
|-----------|----------------|
| Chat dengan UI visual | `elvira_visual.py` |
| VTuber + OBS subtitle | `elvira_vtube.py` |
| Test subtitle OBS | `start_subtitle.py` |
| Chat terminal simpel | `nova_chat.py` |

---

## 🔑 API Key Gratis

**OpenRouter** (direkomendasikan):
- Daftar: https://openrouter.ai
- Gratis, banyak model tersedia
- Model gratis: `openai/gpt-oss-120b:free`, `meta-llama/llama-3.1-8b-instruct:free`

---

## 📝 Lisensi

Project ini untuk pembelajaran dan penggunaan pribadi.
