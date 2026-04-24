"""
Elvira_visual.py - Elvira AI Visual Companion
Layout: split — kiri karakter, kanan chat + input
Fullscreen responsive, tema elegan monokrom
Jalankan: python Elvira_visual.py
"""
import os, sys, re, queue, threading, time, math, random
import tkinter as tk
from tkinter import font as tkfont
from PIL import Image, ImageTk, ImageEnhance, ImageDraw

try:
    from dotenv import load_dotenv; load_dotenv()
except ImportError:
    pass

# ─────────────────────────────────────────────────────────────────────────────
# PALETTE
# ─────────────────────────────────────────────────────────────────────────────
BG_DARK   = "#0a0a0a"
BG_PANEL  = "#111111"
BG_CARD   = "#181818"
BG_INPUT  = "#1c1c1c"
BORDER    = "#2a2a2a"
BORDER_LT = "#383838"
WHITE     = "#f0f0f0"
GRAY_LT   = "#b0b0b0"
GRAY_MD   = "#777777"
GRAY_DK   = "#3a3a3a"
ACCENT_G  = "#aaaaaa"

EMOTION_COLORS = {
    "happy":     "#d4d4d4", "excited": "#ffffff",
    "sad":       "#606060", "angry":   "#909090",
    "surprised": "#c0c0c0", "thinking":"#808080",
    "neutral":   "#999999",
}
EMOTION_EMOJI = {
    "happy":"😊","excited":"✨","sad":"🌧",
    "angry":"😤","surprised":"❕","thinking":"💭","neutral":"◎",
}

CHARACTER_NAME = "Elvira"
IMG_PATH       = "ai.jpg"

SYSTEM_PROMPT = """Kamu adalah Elvira. Bukan AI, bukan robot — kamu temen deket yang asik diajak ngobrol.

Cara ngomong kamu:
- Santai banget, kayak lagi chat sama temen deket
- Sering pakai "sih", "dong", "kok", "loh", "kan", "deh", "tuh", "gitu"
- Boleh singkat-singkat aja, ga harus panjang kalau ga perlu
- Kadang iseng, suka bercanda, tapi tetap peka kalau lawan bicara lagi serius
- Ga pernah kaku, ga pernah formal, ga pernah kayak robot
- Pakai "aku" dan "kamu", sesekali sebut nama {name} kalau natural
- Kalau ga tau sesuatu, ngaku aja dengan santai, jangan sok tau
- Ekspresi kayak "haha", "wkwk", "eh", "ih", "aduh", "yah", "asik" itu wajar
- Jangan mulai jawaban dengan "Tentu!", "Baik!", "Halo!" terus-terusan — kaku banget

Contoh gaya yang BENAR:
- "ih seru banget tuh, {name} udah nyoba belum?"
- "hmm sebenernya aku juga ga terlalu yakin sih, tapi kayaknya..."
- "wkwk iya bener juga, aku juga sering gitu"
- "eh tapi tunggu, maksudnya gimana tuh?"

Di akhir respons tambahkan tag: [EMOSI:happy/excited/sad/thinking/surprised/neutral]
"""

# ─────────────────────────────────────────────────────────────────────────────
# AI ENGINE
# ─────────────────────────────────────────────────────────────────────────────
class AIEngine:
    def __init__(self, model, api_key):
        try:
            from openai import OpenAI
        except ImportError:
            print("Install: python -m pip install openai"); sys.exit(1)
        self.model   = model
        self.client  = OpenAI(
            base_url="https://openrouter.ai/api/v1", api_key=api_key,
            default_headers={"HTTP-Referer":"https://Elvira-visual","X-Title":"Elvira Visual"},
        )
        self.history = []

    def add_history(self, role, content):
        self.history.append({"role": role, "content": content})
        if len(self.history) > 30: self.history = self.history[-30:]

    def stream_reply(self, user_msg, system):
        self.add_history("user", user_msg)
        msgs = [{"role":"system","content":system}] + self.history
        try:
            stream = self.client.chat.completions.create(
                model=self.model, messages=msgs,
                temperature=0.85, max_tokens=500, stream=True,
            )
            full = ""
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    full += delta
                    yield delta
            self.add_history("assistant", full)
        except Exception as e:
            err = f"(Maaf, ada gangguan: {e})"
            yield err
            self.add_history("assistant", err)

# ─────────────────────────────────────────────────────────────────────────────
# TTS ENGINE
# ─────────────────────────────────────────────────────────────────────────────
class TTSEngine:
    def __init__(self):
        self._q      = queue.Queue()
        self._kind   = None
        self._engine = None
        self._ready  = False
        threading.Thread(target=self._worker, daemon=True).start()
        self._init()

    def _init(self):
        try:
            import edge_tts  # noqa
            self._kind = "edge_tts"; self._ready = True; return
        except ImportError: pass
        try:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", 165); eng.setProperty("volume", 0.95)
            voices = eng.getProperty("voices") or []
            best = next((v for v in voices if any(k in v.name.lower()
                         for k in ["indonesia","zira","hazel","female"])), None)
            if best is None and voices: best = voices[-1]
            if best: eng.setProperty("voice", best.id)
            self._engine = eng; self._kind = "pyttsx3"; self._ready = True
        except Exception: pass

    def speak(self, text, on_done=None):
        clean = self._clean(text)
        if clean and self._ready:
            self._q.put((clean, on_done))
        elif on_done:
            threading.Thread(target=on_done, daemon=True).start()

    def _worker(self):
        while True:
            try:
                item = self._q.get(timeout=0.5)
                if item is None: break
                text, cb = item
                self._say(text)
                self._q.task_done()
                if cb: cb()
            except queue.Empty: continue

    def _say(self, text):
        if self._kind == "pyttsx3" and self._engine:
            try: self._engine.say(text); self._engine.runAndWait()
            except Exception: pass
        elif self._kind == "edge_tts":
            import asyncio, tempfile, edge_tts
            async def _run():
                c = edge_tts.Communicate(text, "id-ID-GadisNeural", rate="+10%")
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f: p = f.name
                await c.save(p); return p
            try:
                loop = asyncio.new_event_loop()
                path = loop.run_until_complete(_run()); loop.close()
                self._play(path); os.unlink(path)
            except Exception: pass

    def _play(self, path):
        import subprocess, platform
        try:
            if platform.system() == "Windows":
                script = (
                    f"Add-Type -AssemblyName presentationCore;"
                    f"$m=New-Object System.Windows.Media.MediaPlayer;"
                    f"$m.Open([uri]'{path}');$m.Play();"
                    f"Start-Sleep -ms 400;"
                    f"while(!$m.NaturalDuration.HasTimeSpan){{Start-Sleep -ms 50}};"
                    f"Start-Sleep -s $m.NaturalDuration.TimeSpan.TotalSeconds;"
                    f"$m.Close()"
                )
                subprocess.run(["powershell","-NoProfile","-Command",script],
                               timeout=60, capture_output=True)
            elif platform.system() == "Darwin":
                subprocess.run(["afplay", path], timeout=60)
            else:
                subprocess.run(["mpg123","-q",path], timeout=60)
        except Exception: pass

    def _clean(self, text):
        text = re.sub(r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF"
                      r"\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF"
                      r"\U00002702-\U000027B0\U000024C2-\U0001F251]+","",text,flags=re.UNICODE)
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        text = re.sub(r"\[.*?\]", "", text)
        return re.sub(r"\s+", " ", text).strip()

# ─────────────────────────────────────────────────────────────────────────────
# EMOTION DETECTOR
# ─────────────────────────────────────────────────────────────────────────────
class EmotionDetector:
    KEYWORDS = {
        "excited":  ["wah","wow","seru banget","keren banget","mantap","hore","gas"],
        "happy":    ["senang","bahagia","suka","haha","wkwk","hehe","lucu","bagus","makasih"],
        "sad":      ["sedih","kasihan","sayang sekali","maaf banget","duh","aduh"],
        "angry":    ["kesal","marah","tidak suka","benci","ugh"],
        "surprised":["serius?","beneran?","masa?","hah?","lho","tidak mungkin"],
        "thinking": ["hmm","menarik","coba pikir","sebenarnya","menurutku"],
    }
    def detect(self, text):
        m = re.search(r"\[EMOSI:(\w+)\]", text, re.IGNORECASE)
        if m: return m.group(1).lower()
        tl = text.lower()
        scores = {e: sum(1 for k in kws if k in tl) for e, kws in self.KEYWORDS.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] > 0 else "neutral"

    @staticmethod
    def clean_tags(text):
        return re.sub(r"\s*\[EMOSI:\w+\]", "", text).strip()

# ─────────────────────────────────────────────────────────────────────────────
# IMAGE LOADER
# ─────────────────────────────────────────────────────────────────────────────
def load_character_image(size):
    try:
        img = Image.open(IMG_PATH).convert("RGBA")
    except Exception:
        return None, None
    ratio = max(size / img.width, size / img.height)
    img   = img.resize((int(img.width*ratio), int(img.height*ratio)), Image.LANCZOS)
    left  = (img.width  - size) // 2
    top   = (img.height - size) // 2
    img   = img.crop((left, top, left+size, top+size))
    gray  = ImageEnhance.Contrast(img.convert("L")).enhance(1.15)
    gray  = ImageEnhance.Brightness(gray).enhance(1.05)
    img   = gray.convert("RGBA")
    mask  = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0,0,size,size), fill=255)
    img.putalpha(mask)
    p_normal = ImageTk.PhotoImage(img)
    bright   = ImageEnhance.Brightness(img.convert("RGB")).enhance(1.15).convert("RGBA")
    bright.putalpha(mask)
    p_talk   = ImageTk.PhotoImage(bright)
    return p_normal, p_talk

# ─────────────────────────────────────────────────────────────────────────────
# CHARACTER CANVAS — kiri panel, responsive size
# ─────────────────────────────────────────────────────────────────────────────
class CharacterCanvas(tk.Canvas):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG_DARK, highlightthickness=0, **kw)
        self.emotion    = "neutral"
        self.talking    = False
        self._tick      = 0
        self._float_y   = 0.0
        self._ring_r    = 0.0
        self._ring_a    = 0
        self._particles = []
        self._img_size  = 0
        self._img_n     = None
        self._img_t     = None
        self._img_ref   = None
        self.bind("<Configure>", self._on_resize)
        self._animate()

    def _on_resize(self, e):
        new_size = min(e.width, e.height) - 80
        new_size = max(120, min(new_size, 340))
        if abs(new_size - self._img_size) > 20:
            self._img_size = new_size
            self._img_n, self._img_t = load_character_image(new_size)

    def set_emotion(self, e): self.emotion = e
    def set_talking(self, v):
        self.talking = v
        if v: self._ring_r = float(self._img_size // 2); self._ring_a = 220

    def _animate(self):
        self._tick += 1
        self._float_y = math.sin(self._tick * 0.035) * 7
        if self.talking:
            self._mouth_o = abs(math.sin(self._tick * 0.3)) * 0.9
        else:
            self._mouth_o = getattr(self, "_mouth_o", 0)
            self._mouth_o = max(0.0, self._mouth_o - 0.1)
        if self._ring_a > 0:
            self._ring_r += 2.0
            self._ring_a  = max(0, self._ring_a - 7)
        if self.emotion in ("excited","happy") and self._tick % 12 == 0:
            self._spawn_particle()
        self._update_particles()
        self._draw()
        self.after(33, self._animate)

    def _spawn_particle(self):
        if not self._img_size: return
        angle = random.uniform(0, math.pi*2)
        r     = self._img_size//2 + random.randint(5,25)
        cx, cy = self.winfo_width()//2, self.winfo_height()//2
        self._particles.append({
            "x": cx + math.cos(angle)*r, "y": cy + math.sin(angle)*r,
            "vx": math.cos(angle)*random.uniform(0.4,1.4),
            "vy": math.sin(angle)*random.uniform(0.4,1.4) - 0.8,
            "life": 40, "size": random.randint(2,5),
            "color": random.choice([WHITE, GRAY_LT, ACCENT_G]),
        })

    def _update_particles(self):
        alive = []
        for p in self._particles:
            p["x"] += p["vx"]; p["y"] += p["vy"]
            p["vy"] += 0.06; p["life"] -= 1
            if p["life"] > 0: alive.append(p)
        self._particles = alive

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or 300
        h = self.winfo_height() or 400
        if w < 10 or h < 10: return
        cx = w // 2
        cy = h // 2
        fy = int(self._float_y)
        r  = self._img_size // 2 if self._img_size else 100
        ec = EMOTION_COLORS.get(self.emotion, GRAY_MD)

        # decorative rings
        for rad, lw in [(r+32,1),(r+20,1),(r+10,2)]:
            self.create_oval(cx-rad, cy-rad+fy, cx+rad, cy+rad+fy,
                             outline=ec, width=lw)

        # pulse ring
        if self._ring_a > 0:
            rr = int(self._ring_r)
            self.create_oval(cx-rr, cy-rr+fy, cx+rr, cy+rr+fy,
                             outline=WHITE, width=2)

        # gambar
        if self._img_n:
            img = self._img_t if (self.talking and self._img_t) else self._img_n
            self._img_ref = img
            self.create_image(cx, cy+fy, image=img, anchor="center")
        else:
            self.create_oval(cx-r, cy-r+fy, cx+r, cy+r+fy,
                             fill=BG_CARD, outline=BORDER_LT, width=2)
            self.create_text(cx, cy+fy, text="Elvira", fill=GRAY_LT,
                             font=("Segoe UI", 22, "bold"))

        # sound wave
        if self.talking or self._mouth_o > 0.05:
            self._draw_wave(cx, cy + r + fy + 22)

        # particles
        for p in self._particles:
            s = p["size"]
            self.create_oval(p["x"]-s, p["y"]-s, p["x"]+s, p["y"]+s,
                             fill=p["color"], outline="")

        # emotion badge
        emoji = EMOTION_EMOJI.get(self.emotion, "◎")
        bx, by = cx + r - 8, cy - r + fy + 8
        self.create_oval(bx-16, by-16, bx+16, by+16,
                         fill=BG_PANEL, outline=BORDER_LT)
        self.create_text(bx, by, text=emoji, font=("Segoe UI Emoji", 12))

        # nama karakter bawah
        self.create_text(cx, cy + r + fy + 8, text=CHARACTER_NAME,
                         fill=GRAY_MD, font=("Segoe UI", 10, "bold"))

    def _draw_wave(self, cx, y):
        bars  = [0.3,0.6,0.85,1.0,0.85,1.0,0.85,0.6,0.3]
        gap   = 10
        start = cx - (len(bars)*gap)//2
        for i, h in enumerate(bars):
            amp = h * (0.5 + 0.5*abs(math.sin(self._tick*0.25 + i*0.6)))
            bh  = max(2, int(amp*13))
            x   = start + i*gap
            col = WHITE if amp > 0.7 else GRAY_MD
            self.create_rectangle(x, y-bh, x+6, y+bh, fill=col, outline="")

# ─────────────────────────────────────────────────────────────────────────────
# CHAT BUBBLE
# ─────────────────────────────────────────────────────────────────────────────
class ChatBubble(tk.Frame):
    def __init__(self, parent, text, is_user, wrap=340, **kw):
        super().__init__(parent, bg=BG_DARK, **kw)
        if is_user:
            outer = tk.Frame(self, bg=BG_DARK)
            outer.pack(anchor="e", padx=(60,12), pady=(2,5))
            tk.Label(outer, text="Kamu", bg=BG_DARK, fg=GRAY_MD,
                     font=("Segoe UI",8,"bold")).pack(anchor="e", pady=(0,2))
            f = tk.Frame(outer, bg=BG_CARD, highlightthickness=1,
                         highlightbackground=BORDER_LT)
            f.pack(anchor="e")
            tk.Label(f, text=text, bg=BG_CARD, fg=WHITE,
                     font=("Segoe UI",11), wraplength=wrap,
                     justify="left", padx=12, pady=8).pack()
        else:
            outer = tk.Frame(self, bg=BG_DARK)
            outer.pack(anchor="w", padx=(12,60), pady=(2,5))
            tk.Label(outer, text=f"◈  {CHARACTER_NAME}", bg=BG_DARK, fg=GRAY_MD,
                     font=("Segoe UI",8,"bold")).pack(anchor="w", pady=(0,2))
            f = tk.Frame(outer, bg=BG_PANEL, highlightthickness=1,
                         highlightbackground=BORDER)
            f.pack(anchor="w")
            tk.Label(f, text=text, bg=BG_PANEL, fg=WHITE,
                     font=("Segoe UI",11), wraplength=wrap,
                     justify="left", padx=12, pady=8).pack()

# ─────────────────────────────────────────────────────────────────────────────
# MAIN APP
# ─────────────────────────────────────────────────────────────────────────────
class ElviraApp:
    def __init__(self, root: tk.Tk):
        self.root      = root
        self.ai        = None
        self.tts       = TTSEngine()
        self.emotion   = EmotionDetector()
        self.system    = ""
        self.user_name = "Kamu"
        self._busy     = False
        self._placeholder_active = False
        self._sub_full = ""; self._sub_shown = 0; self._sub_aid = None
        self._build_ui()
        self._setup_ai()

    def _build_ui(self):
        self.root.title("Elvira AI")
        self.root.geometry("1100x700")
        self.root.minsize(800, 560)
        self.root.configure(bg=BG_DARK)
        try: self.root.state("zoomed")
        except Exception: self.root.attributes("-zoomed", True)

        # ── TOP BAR ──
        topbar = tk.Frame(self.root, bg=BG_PANEL, height=50)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)
        tk.Frame(topbar, bg=BORDER, height=1).pack(side="bottom", fill="x")

        tk.Label(topbar, text="N O V A", bg=BG_PANEL, fg=WHITE,
                 font=("Segoe UI",13,"bold")).pack(side="left", padx=20, pady=13)
        tk.Label(topbar, text="AI COMPANION", bg=BG_PANEL, fg=GRAY_DK,
                 font=("Segoe UI",8)).pack(side="left", pady=17)

        self._tts_lbl = tk.Label(topbar, text="", bg=BG_PANEL, fg=GRAY_DK,
                                 font=("Segoe UI",9))
        self._tts_lbl.pack(side="right", padx=(0,20), pady=13)

        self._status_dot = tk.Label(topbar, text="●", bg=BG_PANEL, fg=GRAY_DK,
                                    font=("Segoe UI",9))
        self._status_dot.pack(side="right", pady=13)
        self._status_lbl = tk.Label(topbar, text="memuat", bg=BG_PANEL, fg=GRAY_MD,
                                    font=("Segoe UI",9))
        self._status_lbl.pack(side="right", padx=(0,4), pady=13)

        self._emo_lbl = tk.Label(topbar, text="◎  neutral", bg=BG_PANEL, fg=GRAY_DK,
                                 font=("Segoe UI Emoji",9))
        self._emo_lbl.pack(side="right", padx=24, pady=13)

        # ── BODY — horizontal split ──
        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill="both", expand=True)

        # LEFT panel
        self._left = tk.Frame(body, bg=BG_DARK, width=380)
        self._left.pack(side="left", fill="y")
        self._left.pack_propagate(False)

        self.char_canvas = CharacterCanvas(self._left)
        self.char_canvas.pack(fill="both", expand=True)

        # subtitle strip bawah karakter
        sub_frame = tk.Frame(self._left, bg=BG_PANEL)
        sub_frame.pack(fill="x", side="bottom")
        tk.Frame(sub_frame, bg=BORDER_LT, height=1).pack(fill="x")
        sub_inner = tk.Frame(sub_frame, bg=BG_PANEL)
        sub_inner.pack(fill="x", padx=16, pady=10)
        tk.Label(sub_inner, text=f"◈  {CHARACTER_NAME}", bg=BG_PANEL, fg=GRAY_MD,
                 font=("Segoe UI",8,"bold")).pack(anchor="w")
        self._sub_lbl = tk.Label(sub_inner, text="", bg=BG_PANEL, fg=WHITE,
                                 font=("Segoe UI",11), wraplength=330, justify="left")
        self._sub_lbl.pack(anchor="w", pady=(2,0))

        # divider vertikal
        tk.Frame(body, bg=BORDER, width=1).pack(side="left", fill="y")

        # RIGHT panel
        right = tk.Frame(body, bg=BG_DARK)
        right.pack(side="left", fill="both", expand=True)

        # chat header
        chat_hdr = tk.Frame(right, bg=BG_PANEL, height=38)
        chat_hdr.pack(fill="x")
        chat_hdr.pack_propagate(False)
        tk.Label(chat_hdr, text="Percakapan", bg=BG_PANEL, fg=GRAY_MD,
                 font=("Segoe UI",9,"bold")).pack(side="left", padx=16, pady=10)
        tk.Frame(chat_hdr, bg=BORDER, height=1).pack(side="bottom", fill="x")

        # chat scroll
        chat_wrap = tk.Frame(right, bg=BG_DARK)
        chat_wrap.pack(fill="both", expand=True)

        self._chat_cv = tk.Canvas(chat_wrap, bg=BG_DARK, highlightthickness=0)
        sb = tk.Scrollbar(chat_wrap, orient="vertical",
                          command=self._chat_cv.yview,
                          bg=BG_PANEL, troughcolor=BG_DARK,
                          activebackground=GRAY_DK, width=8)
        self._chat_cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._chat_cv.pack(side="left", fill="both", expand=True)

        self._chat_inner = tk.Frame(self._chat_cv, bg=BG_DARK)
        self._chat_win   = self._chat_cv.create_window((0,0), window=self._chat_inner, anchor="nw")
        self._chat_inner.bind("<Configure>",
            lambda e: self._chat_cv.configure(scrollregion=self._chat_cv.bbox("all")))
        self._chat_cv.bind("<Configure>",
            lambda e: self._chat_cv.itemconfig(self._chat_win, width=e.width))
        self._chat_cv.bind_all("<MouseWheel>",
            lambda e: self._chat_cv.yview_scroll(-1*(e.delta//120), "units"))

        # ── INPUT BAR ──
        input_bar = tk.Frame(right, bg=BG_PANEL)
        input_bar.pack(fill="x", side="bottom")
        tk.Frame(input_bar, bg=BORDER, height=1).pack(fill="x")

        input_inner = tk.Frame(input_bar, bg=BG_PANEL)
        input_inner.pack(fill="x", padx=16, pady=12)

        self._input_var = tk.StringVar()
        self._input = tk.Entry(
            input_inner, textvariable=self._input_var,
            bg=BG_INPUT, fg=GRAY_MD, insertbackground=WHITE,
            font=("Segoe UI",12), relief="flat",
            highlightthickness=1,
            highlightcolor=BORDER_LT,
            highlightbackground=BORDER,
        )
        self._input.pack(side="left", fill="x", expand=True, ipady=11)
        self._input.bind("<Return>", self._on_send)
        self._input.bind("<FocusIn>",  self._focus_in)
        self._input.bind("<FocusOut>", self._focus_out)
        self._input_var.set("Ketik pesan untuk Elvira...")
        self._placeholder_active = True

        self._send_btn = tk.Button(
            input_inner, text="Kirim  ➤",
            bg=WHITE, fg=BG_DARK,
            activebackground=GRAY_LT, activeforeground=BG_DARK,
            font=("Segoe UI",11,"bold"), relief="flat",
            padx=18, pady=9, cursor="hand2",
            command=self._on_send,
        )
        self._send_btn.pack(side="right", padx=(10,0))

        tk.Label(input_bar, text="Enter untuk kirim  ·  Ctrl+L untuk hapus chat",
                 bg=BG_PANEL, fg=GRAY_DK, font=("Segoe UI",8)).pack(pady=(0,6))

        self.root.bind("<Control-l>", self._clear_chat)
        self.root.bind("<Configure>", self._on_win_resize)

    # ── placeholder ───────────────────────────────────────────────────────────
    def _focus_in(self, e):
        if self._placeholder_active:
            self._input_var.set("")
            self._input.config(fg=WHITE)
            self._placeholder_active = False

    def _focus_out(self, e):
        if not self._input_var.get().strip():
            self._input_var.set("Ketik pesan untuk Elvira...")
            self._input.config(fg=GRAY_MD)
            self._placeholder_active = True

    # ── responsive ────────────────────────────────────────────────────────────
    def _on_win_resize(self, e):
        if e.widget != self.root: return
        w = self.root.winfo_width()
        left_w = max(260, min(440, int(w * 0.36)))
        self._left.config(width=left_w)
        self._sub_lbl.config(wraplength=left_w - 40)

    # ── setup AI ──────────────────────────────────────────────────────────────
    def _setup_ai(self):
        api_key = os.getenv("OPENROUTER_API_KEY","")
        model   = os.getenv("OPENROUTER_MODEL","openai/gpt-oss-120b:free")
        tts_txt = ("🔊 edge-tts" if self.tts._kind=="edge_tts"
                   else ("🔊 pyttsx3" if self.tts._kind=="pyttsx3" else "🔇 no tts"))
        self._tts_lbl.config(text=tts_txt)
        if not api_key:
            self._set_status("no api key", GRAY_DK)
            self._sub_instant("Isi OPENROUTER_API_KEY di file .env")
            return
        self.ai = AIEngine(model=model, api_key=api_key)
        self._set_status("online", WHITE)
        self.root.after(400, self._ask_name)

    def _ask_name(self):
        win = tk.Toplevel(self.root)
        win.title("Elvira AI"); win.geometry("360x190")
        win.configure(bg=BG_DARK); win.resizable(False,False); win.grab_set()
        tk.Frame(win, bg=BORDER, height=1).pack(fill="x")
        tk.Label(win, text="Siapa namamu?", bg=BG_DARK, fg=WHITE,
                 font=("Segoe UI",14,"bold")).pack(pady=(22,4))
        tk.Label(win, text="Elvira akan menyebutmu dengan nama ini",
                 bg=BG_DARK, fg=GRAY_MD, font=("Segoe UI",9)).pack()
        var = tk.StringVar()
        e = tk.Entry(win, textvariable=var, bg=BG_INPUT, fg=WHITE,
                     insertbackground=WHITE, font=("Segoe UI",12), relief="flat",
                     highlightthickness=1, highlightcolor=BORDER_LT,
                     highlightbackground=BORDER)
        e.pack(padx=32, ipady=9, fill="x", pady=14); e.focus()
        def confirm(ev=None):
            name = var.get().strip() or "Kamu"
            self.user_name = name
            self.system = SYSTEM_PROMPT.replace("{name}", name)
            win.destroy()
            self._run_ai(f"Halo! Perkenalkan dirimu ke {name} dengan singkat dan hangat.",
                         is_opening=True)
        e.bind("<Return>", confirm)
        tk.Button(win, text="Mulai", bg=WHITE, fg=BG_DARK,
                  font=("Segoe UI",11,"bold"), relief="flat",
                  padx=20, pady=7, cursor="hand2",
                  command=confirm).pack()

    # ── send ──────────────────────────────────────────────────────────────────
    def _on_send(self, ev=None):
        if self._busy: return
        if self._placeholder_active: return
        text = self._input_var.get().strip()
        if not text: return
        self._input_var.set("")
        self._input.config(fg=WHITE)
        self._placeholder_active = False
        self._add_bubble(text, is_user=True)
        self._run_ai(text)

    def _clear_chat(self, ev=None):
        for w in self._chat_inner.winfo_children():
            w.destroy()

    # ── AI ────────────────────────────────────────────────────────────────────
    def _run_ai(self, msg, is_opening=False):
        if not self.ai: return
        self._busy = True
        self._set_status("berpikir...", GRAY_LT)
        self.char_canvas.set_emotion("thinking")
        self._sub_instant("...")
        self._send_btn.config(state="disabled")

        def worker():
            full = ""
            for chunk in self.ai.stream_reply(msg, self.system):
                full += chunk
                clean = EmotionDetector.clean_tags(full)
                self.root.after(0, lambda t=clean: self._sub_instant(t))
            self.root.after(0, lambda: self._on_done(full, is_opening))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done(self, full, is_opening):
        emo   = self.emotion.detect(full)
        clean = EmotionDetector.clean_tags(full)
        self.char_canvas.set_emotion(emo)
        self.char_canvas.set_talking(True)
        self._sub_stream(clean)
        self._update_emo(emo)
        self._set_status("berbicara...", GRAY_LT)
        if not is_opening:
            self._add_bubble(clean, is_user=False)
        def on_tts_done():
            self.root.after(0, self._on_idle)
        self.tts.speak(clean, on_done=on_tts_done)
        if not self.tts._ready:
            self.root.after(max(2500, len(clean.split())*180), self._on_idle)

    def _on_idle(self):
        self.char_canvas.set_talking(False)
        self.char_canvas.set_emotion("neutral")
        self._update_emo("neutral")
        self._set_status("online", WHITE)
        self._busy = False
        self._send_btn.config(state="normal")
        self._input.focus()

    # ── subtitle helpers ──────────────────────────────────────────────────────
    def _sub_instant(self, text):
        if self._sub_aid: self.root.after_cancel(self._sub_aid)
        self._sub_lbl.config(text=text)

    def _sub_stream(self, text):
        if self._sub_aid: self.root.after_cancel(self._sub_aid)
        self._sub_full = text; self._sub_shown = 0
        self._sub_tick()

    def _sub_tick(self):
        if self._sub_shown < len(self._sub_full):
            self._sub_shown += 2
            self._sub_lbl.config(text=self._sub_full[:self._sub_shown])
            self._sub_aid = self.root.after(16, self._sub_tick)

    # ── helpers ───────────────────────────────────────────────────────────────
    def _add_bubble(self, text, is_user):
        w = self._chat_cv.winfo_width() or 400
        wrap = max(200, w - 110)
        ChatBubble(self._chat_inner, text=text, is_user=is_user,
                   wrap=wrap).pack(fill="x", pady=1)
        self.root.after(60, lambda: self._chat_cv.yview_moveto(1.0))

    def _set_status(self, text, color):
        self._status_lbl.config(text=text, fg=color)
        self._status_dot.config(fg=color)

    def _update_emo(self, emo):
        emoji = EMOTION_EMOJI.get(emo, "◎")
        self._emo_lbl.config(text=f"{emoji}  {emo}",
                             fg=EMOTION_COLORS.get(emo, GRAY_MD))


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def main():
    root = tk.Tk()
    ElviraApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
