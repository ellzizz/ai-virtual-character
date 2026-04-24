"""
elvira_subtitle_server.py
OBS URL : http://localhost:7860
Test    : http://localhost:7860/test
"""
import re, json, threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import List

_line   = ""
_lock   = threading.Lock()

def set_line(text: str):
    global _line
    with _lock: _line = text

def clear():
    global _line
    with _lock: _line = ""

def split_sentences(text: str) -> List[str]:
    raw = re.split(r'(?<=[.!?,])\s+', text.strip())
    out, buf = [], ""
    for p in raw:
        p = p.strip()
        if not p: continue
        if len(buf) + len(p) + 1 < 65: buf = (buf + " " + p).strip()
        else:
            if buf: out.append(buf)
            buf = p
    if buf: out.append(buf)
    return out if out else [text]

# ── OBS page — zero fancy CSS, max compatibility ─────────────────────────────
OBS_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{
  background:transparent;
  width:1920px;height:1080px;
  display:flex;align-items:flex-end;justify-content:center;
  overflow:hidden;
  font-family:'Segoe UI',Arial,sans-serif;
}
#wrap{width:900px;margin-bottom:52px;text-align:center}
#tag{
  display:none;align-items:center;justify-content:center;
  gap:8px;margin-bottom:8px;
}
#tag.on{display:flex}
.d{width:6px;height:6px;border-radius:50%;background:#c084fc}
.n{font-size:11px;font-weight:700;letter-spacing:3px;
   text-transform:uppercase;color:#c084fc}
#box{
  display:none;
  position:relative;
  padding:14px 32px 16px;
  border-radius:12px;
  background:rgba(12,4,28,0.88);
  border:1px solid rgba(192,132,252,0.6);
  box-shadow:0 0 40px rgba(139,92,246,0.35);
}
#box.on{display:inline-block}
#box::before{
  content:'';position:absolute;
  top:0;left:18%;right:18%;height:2px;border-radius:2px;
  background:linear-gradient(90deg,transparent,#c084fc,transparent);
}
#txt{
  font-size:23px;font-weight:600;color:#f0e6ff;
  line-height:1.5;text-shadow:0 2px 10px rgba(0,0,0,0.95);
}
</style></head>
<body>
<div id="wrap">
  <div id="tag"><div class="d"></div><span class="n">Elvira</span><div class="d"></div></div>
  <div id="box"><span id="txt"></span></div>
</div>
<script>
var txt=document.getElementById('txt'),
    box=document.getElementById('box'),
    tag=document.getElementById('tag'),
    last='';
function upd(t){
  if(t===last)return;last=t;
  if(t){txt.textContent=t;box.className='on';tag.className='on';}
  else{box.className='';tag.className='';txt.textContent='';}
}
function poll(){
  var x=new XMLHttpRequest();
  x.open('GET','/state?t='+Date.now(),true);
  x.timeout=3000;
  x.onreadystatechange=function(){
    if(x.readyState!==4)return;
    if(x.status===200){try{upd((JSON.parse(x.responseText).line||'').trim())}catch(e){}}
    setTimeout(poll,150);
  };
  x.ontimeout=x.onerror=function(){setTimeout(poll,500);};
  x.send();
}
poll();
</script>
</body></html>"""

# ── Test page ─────────────────────────────────────────────────────────────────
TEST_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Subtitle Test</title><style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#0f0f1a;font-family:'Segoe UI',sans-serif;color:#fff;
     min-height:100vh;display:flex;flex-direction:column}
#prev{
  flex:1;min-height:260px;
  background:linear-gradient(135deg,#0f0f1a,#1a0f2e);
  display:flex;align-items:flex-end;justify-content:center;
  padding-bottom:36px;position:relative;
}
#lbl{position:absolute;top:10px;left:14px;font-size:10px;
     letter-spacing:2px;color:#333;text-transform:uppercase}
#wrap{width:860px;max-width:95vw;text-align:center}
#tag{display:none;align-items:center;justify-content:center;gap:8px;margin-bottom:8px}
#tag.on{display:flex}
.d{width:6px;height:6px;border-radius:50%;background:#c084fc}
.n{font-size:11px;font-weight:700;letter-spacing:3px;text-transform:uppercase;color:#c084fc}
#box{display:none;position:relative;padding:14px 32px 16px;border-radius:12px;
     background:rgba(12,4,28,0.88);border:1px solid rgba(192,132,252,0.6);
     box-shadow:0 0 40px rgba(139,92,246,0.35)}
#box.on{display:inline-block}
#box::before{content:'';position:absolute;top:0;left:18%;right:18%;height:2px;
  border-radius:2px;background:linear-gradient(90deg,transparent,#c084fc,transparent)}
#txt{font-size:23px;font-weight:600;color:#f0e6ff;
     line-height:1.5;text-shadow:0 2px 10px rgba(0,0,0,0.95)}
#ctrl{background:#111122;border-top:1px solid #2a2a4a;padding:18px 20px;
      display:flex;flex-direction:column;gap:10px}
#ctrl h3{font-size:10px;letter-spacing:2px;color:#555;text-transform:uppercase}
.row{display:flex;gap:8px;flex-wrap:wrap}
button{padding:8px 16px;border:1px solid #3a2a5a;border-radius:8px;
       background:#1e1040;color:#c084fc;font-size:13px;cursor:pointer}
button:hover{background:#2d1a5e;border-color:#c084fc}
.clr{color:#666;border-color:#333;background:#1a1a1a}
#st{font-size:11px;color:#555;display:flex;align-items:center;gap:6px}
#sd{width:6px;height:6px;border-radius:50%;background:#333}
#sd.on{background:#c084fc}
</style></head>
<body>
<div id="prev">
  <span id="lbl">Preview — sama dengan tampilan OBS</span>
  <div id="wrap">
    <div id="tag"><div class="d"></div><span class="n">Elvira</span><div class="d"></div></div>
    <div id="box"><span id="txt"></span></div>
  </div>
</div>
<div id="ctrl">
  <h3>Test Subtitle</h3>
  <div class="row">
    <button onclick="s('hei, aku Elvira!')">Hei Elvira</button>
    <button onclick="s('wkwk iya bener juga sih, aku juga sering gitu')">Santai</button>
    <button onclick="s('hmm sebenernya aku ga terlalu yakin sih...')">Thinking</button>
    <button onclick="s('eh seru banget tuh, udah nyoba belum?')">Excited</button>
    <button onclick="s('aduh maaf ya, aku ga tau soal itu')">Maaf</button>
    <button class="clr" onclick="s('')">Clear</button>
  </div>
  <div id="st"><div id="sd"></div><span id="sm">Menghubungkan...</span></div>
</div>
<script>
var txt=document.getElementById('txt'),
    box=document.getElementById('box'),
    tag=document.getElementById('tag'),
    sd=document.getElementById('sd'),
    sm=document.getElementById('sm'),
    last='';

function upd(t){
  if(t===last)return;last=t;
  if(t){txt.textContent=t;box.className='on';tag.className='on';}
  else{box.className='';tag.className='';txt.textContent='';}
}
function poll(){
  var x=new XMLHttpRequest();
  x.open('GET','/state?t='+Date.now(),true);x.timeout=3000;
  x.onreadystatechange=function(){
    if(x.readyState!==4)return;
    if(x.status===200){
      try{var d=JSON.parse(x.responseText);upd((d.line||'').trim());
          sd.className='on';sm.textContent=last?'Menampilkan: "'+last+'"':'Server aktif';}
      catch(e){}
    }else{sd.className='';sm.textContent='Server tidak terhubung';}
    setTimeout(poll,150);
  };
  x.ontimeout=x.onerror=function(){sd.className='';sm.textContent='Server tidak terhubung';setTimeout(poll,500);};
  x.send();
}
function s(text){
  var x=new XMLHttpRequest();
  x.open('GET','/set?text='+encodeURIComponent(text),true);x.send();
}
poll();
</script>
</body></html>"""

# ── HTTP Handler ──────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/':
            self._resp(200, 'text/html; charset=utf-8', OBS_HTML.encode())
        elif p == '/state':
            with _lock: body = json.dumps({"line": _line}).encode()
            self._resp(200, 'application/json', body)
        elif p == '/test':
            self._resp(200, 'text/html; charset=utf-8', TEST_HTML.encode())
        elif p == '/set':
            from urllib.parse import urlparse, parse_qs, unquote_plus
            qs = parse_qs(urlparse(self.path).query)
            t  = unquote_plus(qs.get('text',[''])[0])
            set_line(t) if t else clear()
            self._resp(200, 'text/plain', b'ok')
        else:
            self._resp(404, 'text/plain', b'not found')

    def _resp(self, code, ct, body):
        self.send_response(code)
        self.send_header('Content-Type', ct)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

# ── Start/Stop ────────────────────────────────────────────────────────────────
_server = None

def start(port: int = 7860):
    global _server
    _server = HTTPServer(('0.0.0.0', port), Handler)
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    print(f"  🌐 Subtitle OBS  : http://localhost:{port}")
    print(f"  🧪 Test preview  : http://localhost:{port}/test")

def stop():
    global _server
    if _server: _server.shutdown(); _server = None
