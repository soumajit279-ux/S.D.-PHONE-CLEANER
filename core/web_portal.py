"""Built-in Local Download & Android Phone Companion Portal (FastAPI + PWA).

Serves:
1. Clean Blue & White Android Phone Web/PWA interface (runs in Chrome on Android
   with zero APK sideloading / Play Protect blocks).
2. Downloadable portable Windows 11 ZIP archive of S.D.PHONE CLEANER.
"""

from __future__ import annotations

import io
import socket
import sys
import threading
import zipfile
from pathlib import Path

import qrcode
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response, StreamingResponse

APP_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))

SKIP_ZIP_PARTS = {"__pycache__", ".pytest_cache", "dist", "build", ".git", "demo_phone_storage"}


def get_local_lan_ip() -> str:
    """Best-effort LAN IPv4 address for connecting an Android phone on the same Wi-Fi."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def create_windows_zip_bytes() -> bytes:
    """Package S.D.PHONE CLEANER Windows 11 software into a clean downloadable ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in APP_ROOT.rglob("*"):
            if not file_path.is_file():
                continue
            rel = file_path.relative_to(APP_ROOT)
            if any(part in SKIP_ZIP_PARTS for part in rel.parts):
                continue
            zf.write(file_path, arcname=str(Path("S.D.PHONE_CLEANER") / rel))
    buf.seek(0)
    return buf.read()


def make_qr_png_bytes(url: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0B57D0", back_color="#FFFFFF")
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


ANDROID_PWA_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#1A73E8" />
  <link rel="manifest" href="/manifest.json" />
  <title>S.D.PHONE CLEANER</title>
  <style>
    :root {
      --blue: #1A73E8;
      --blue-dark: #0B57D0;
      --blue-soft: #E8F0FE;
      --bg: #F4F8FF;
      --card: #FFFFFF;
      --text: #1E293B;
      --muted: #64748B;
      --border: #DCE6F5;
      --danger: #DC2626;
      --green: #0F9D58;
    }
    * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header {
      background: linear-gradient(135deg, var(--blue), var(--blue-dark));
      color: #fff; padding: 18px 20px; position: sticky; top: 0; z-index: 10;
      box-shadow: 0 4px 16px rgba(26,115,232,0.22);
    }
    header h1 { margin: 0; font-size: 20px; letter-spacing: 0.4px; }
    header p { margin: 4px 0 0; font-size: 13px; opacity: 0.92; }
    .container { max-width: 960px; margin: 18px auto; padding: 0 14px 40px; }
    .card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 14px; padding: 16px; margin-bottom: 14px;
      box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .shield {
      display: flex; gap: 10px; align-items: flex-start;
      background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 12px;
      padding: 12px 14px; font-size: 13px; color: #1E3A8A; margin-bottom: 14px;
    }
    .btn-row { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px; }
    .btn {
      border: none; border-radius: 10px; padding: 11px 16px; font-weight: 600;
      cursor: pointer; font-size: 14px; text-decoration: none; display: inline-flex;
      align-items: center; gap: 8px;
    }
    .btn-primary { background: var(--blue); color: #fff; }
    .btn-primary:hover { background: var(--blue-dark); }
    .btn-outline { background: var(--blue-soft); color: var(--blue-dark); }
    .btn-danger { background: var(--danger); color: #fff; }
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
    .stat {
      background: #F8FAFC; border: 1px solid var(--border); border-radius: 12px;
      padding: 12px;
    }
    .stat .label { font-size: 12px; color: var(--muted); }
    .stat .val { font-size: 18px; font-weight: 700; color: var(--blue-dark); margin-top: 4px; }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
    .tab {
      padding: 8px 14px; border-radius: 999px; border: 1px solid var(--border);
      background: #fff; color: var(--text); font-weight: 600; cursor: pointer; font-size: 13px;
    }
    .tab.active { background: var(--blue); color: #fff; border-color: var(--blue); }
    .file-row {
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 10px 8px; border-bottom: 1px solid #EEF2F7; font-size: 13px;
    }
    .file-row img { width: 46px; height: 46px; object-fit: cover; border-radius: 8px; border: 1px solid var(--border); }
    .badge {
      display: inline-block; padding: 3px 8px; border-radius: 999px; font-size: 11px;
      font-weight: 600; background: var(--blue-soft); color: var(--blue-dark);
    }
    .modal-bg {
      position: fixed; inset: 0; background: rgba(15,23,42,0.55);
      display: none; align-items: center; justify-content: center; padding: 16px; z-index: 50;
    }
    .modal {
      background: #fff; border-radius: 16px; max-width: 480px; width: 100%;
      padding: 20px; border: 2px solid var(--blue);
    }
  </style>
</head>
<body>
  <header>
    <h1>S.D.PHONE CLEANER</h1>
    <p>Blue &amp; White Clean Storage Analyzer • Safe for Android &amp; Windows 11</p>
  </header>
  <div class="container">
    <div class="shield">
      <div>🛡️</div>
      <div>
        <strong>Phone Security Safe:</strong> Runs directly in your phone browser (PWA) or via Windows 11 USB File Transfer—never installs risky background APKs, never triggers Play Protect warnings, and <strong>always asks permission before deleting any file</strong>.
      </div>
    </div>

    <div class="card">
      <h2 style="margin:0 0 6px;font-size:17px;">1. Scan Phone Storage (Photos, Videos, APKs, Files)</h2>
      <p style="margin:0;color:var(--muted);font-size:13px;">
        Tap <strong>Select Phone Folder</strong> (choose <em>DCIM</em>, <em>Download</em>, or <em>WhatsApp</em>) or pick files. Chrome may say &ldquo;Upload&rdquo;—nothing leaves your phone; everything stays 100% offline on your device.
      </p>
      <div class="btn-row">
        <label class="btn btn-primary">
          📂 Select Phone Folder
          <input id="picker" type="file" multiple webkitdirectory style="display:none" />
        </label>
        <label class="btn btn-outline">
          🖼️ Pick Photos / Videos / APKs
          <input id="multiPicker" type="file" multiple style="display:none" />
        </label>
        <button class="btn btn-outline" type="button" onclick="loadMobileDemo()">✨ Try Sample Demo</button>
        <a class="btn btn-outline" href="/download/windows">💻 Windows 11 (.zip)</a>
      </div>
      <div id="scanStatus" style="margin-top:10px;font-size:13px;font-weight:600;color:#0B57D0;"></div>
    </div>

    <div class="stats" id="statsGrid">
      <div class="stat"><div class="label">Total Scanned</div><div class="val" id="stTotal">0 B</div></div>
      <div class="stat"><div class="label">Photos</div><div class="val" id="stPhotos">0</div></div>
      <div class="stat"><div class="label">Videos</div><div class="val" id="stVideos">0</div></div>
      <div class="stat"><div class="label">APKs</div><div class="val" id="stApks">0</div></div>
      <div class="stat"><div class="label">Files &amp; Docs</div><div class="val" id="stFiles">0</div></div>
      <div class="stat"><div class="label">Duplicates Found</div><div class="val" id="stDups">0</div></div>
    </div>

    <div class="card" style="margin-top:14px;">
      <div class="tabs">
        <button class="tab active" onclick="showTab('all', this)">All Data</button>
        <button class="tab" onclick="showTab('Photos', this)">Photos</button>
        <button class="tab" onclick="showTab('Videos', this)">Videos</button>
        <button class="tab" onclick="showTab('APKs', this)">APKs</button>
        <button class="tab" onclick="showTab('Files', this)">Files &amp; Docs</button>
        <button class="tab" onclick="showTab('dups', this)">Duplicate Files &amp; Photos</button>
      </div>
      <div id="listArea" style="color:var(--muted);font-size:13px;">
        No files scanned yet. Choose a phone folder or files above to begin.
      </div>
      <div id="actionBar" style="margin-top:12px;display:none;">
        <button class="btn btn-danger" onclick="requestDeletePermission()">Review &amp; Delete Selected</button>
      </div>
    </div>
  </div>

  <div class="modal-bg" id="permModal">
    <div class="modal">
      <h3 style="margin-top:0;color:#0B57D0;">Permission Required Before Deleting</h3>
      <p id="permText" style="font-size:13px;color:#334155;"></p>
      <label style="display:flex;gap:8px;align-items:center;font-size:13px;margin:12px 0;">
        <input type="checkbox" id="permCheck" />
        I give explicit permission to remove these selected items from the list/device.
      </label>
      <div class="btn-row" style="justify-content:flex-end;">
        <button class="btn btn-outline" onclick="closePerm()">Cancel</button>
        <button class="btn btn-danger" onclick="confirmDelete()">Grant Permission &amp; Clean</button>
      </div>
    </div>
  </div>

<script>
let scanned = [];
let dupGroups = [];
let currentTab = 'all';
let selectedPaths = new Set();

function setStatus(msg) {
  const el = document.getElementById('scanStatus');
  if (el) el.textContent = msg;
}
function fmt(b) {
  const u = ['B','KB','MB','GB']; let i = 0; let v = b;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return (i === 0 ? v : v.toFixed(2)) + ' ' + u[i];
}
function classify(name) {
  const ext = (name.split('.').pop() || '').toLowerCase();
  if (['jpg','jpeg','png','webp','heic','heif','gif','bmp'].includes(ext)) return 'Photos';
  if (['mp4','mkv','mov','avi','3gp','webm','m4v'].includes(ext)) return 'Videos';
  if (['apk','xapk','apks'].includes(ext)) return 'APKs';
  return 'Files';
}
function fastBytesSignature(bytes, size) {
  // Pure-JS 64-bit dual FNV-1a signature (works offline on file:// & content:// without crypto.subtle)
  let h1 = 0x811c9dc5;
  let h2 = 0x9e3779b9;
  for (let i = 0; i < bytes.length; i++) {
    h1 ^= bytes[i];
    h1 = Math.imul(h1, 0x01000193) >>> 0;
    h2 ^= bytes[i];
    h2 = Math.imul(h2, 0x85ebca6b) >>> 0;
  }
  return size + '_' + h1.toString(16) + '_' + h2.toString(16);
}
async function fingerprintFile(file) {
  const chunk = 65536;
  const headBuf = await file.slice(0, Math.min(chunk, file.size)).arrayBuffer();
  let sampleBytes;
  if (file.size > chunk * 2) {
    const tailBuf = await file.slice(file.size - chunk, file.size).arrayBuffer();
    sampleBytes = new Uint8Array(headBuf.byteLength + tailBuf.byteLength);
    sampleBytes.set(new Uint8Array(headBuf), 0);
    sampleBytes.set(new Uint8Array(tailBuf), headBuf.byteLength);
  } else {
    sampleBytes = new Uint8Array(headBuf);
  }
  if (window.crypto && window.crypto.subtle && file.size <= 15 * 1024 * 1024) {
    const fullBuf = file.size <= chunk * 2 ? headBuf : await file.arrayBuffer();
    const hash = await window.crypto.subtle.digest('SHA-256', fullBuf);
    return Array.from(new Uint8Array(hash)).map(b => b.toString(16).padStart(2,'0')).join('');
  }
  return fastBytesSignature(sampleBytes, file.size);
}
async function handleFiles(fileList) {
  try {
    const list = Array.from(fileList || []);
    if (!list.length) {
      setStatus('No files were returned by the phone picker. Try "Pick Photos / Videos / APKs" or open in Chrome.');
      return;
    }
    setStatus('Scanning ' + list.length + ' file(s)...');
    scanned = []; dupGroups = []; selectedPaths.clear();
    const bySize = {};
    for (const f of list) {
      const cat = classify(f.name);
      const item = {
        file: f,
        name: f.name,
        path: f.webkitRelativePath || f.name,
        size: f.size,
        cat: cat,
        url: (cat === 'Photos' && f.size < 25 * 1024 * 1024) ? URL.createObjectURL(f) : null
      };
      scanned.push(item);
      bySize[f.size] = bySize[f.size] || [];
      bySize[f.size].push(item);
    }
    updateStats();
    renderList();

    setStatus('Found ' + scanned.length + ' file(s). Checking duplicates...');
    const byHash = {};
    let checked = 0;
    for (const size in bySize) {
      if (bySize[size].length < 2 || Number(size) === 0) continue;
      for (const item of bySize[size]) {
        try {
          const h = await fingerprintFile(item.file);
          byHash[h] = byHash[h] || [];
          byHash[h].push(item);
        } catch (err) {
          console.warn('Skip hash', item.name, err);
        }
        checked++;
        if (checked % 10 === 0) setStatus('Checking duplicates (' + checked + ')...');
      }
    }
    for (const h in byHash) {
      if (byHash[h].length >= 2) dupGroups.push(byHash[h]);
    }
    updateStats();
    renderList();
    setStatus('Scan complete: ' + scanned.length + ' file(s), ' + dupGroups.length + ' duplicate group(s) found.');
  } catch (e) {
    setStatus('Scan note: ' + (e && e.message ? e.message : e));
  }
}
function loadMobileDemo() {
  scanned = [
    { name: 'IMG_2026_Beach.jpg', path: 'DCIM/Camera/IMG_2026_Beach.jpg', size: 2450000, cat: 'Photos', url: null },
    { name: 'IMG_2026_Beach_copy.jpg', path: 'WhatsApp/Media/IMG_2026_Beach_copy.jpg', size: 2450000, cat: 'Photos', url: null },
    { name: 'ScreenRec_Game.mp4', path: 'Movies/ScreenRec_Game.mp4', size: 42500000, cat: 'Videos', url: null },
    { name: 'GameHelper_v2.apk', path: 'Download/GameHelper_v2.apk', size: 18400000, cat: 'APKs', url: null },
    { name: 'GameHelper_v2 (1).apk', path: 'Download/GameHelper_v2 (1).apk', size: 18400000, cat: 'APKs', url: null },
    { name: 'Notes_2026.pdf', path: 'Documents/Notes_2026.pdf', size: 950000, cat: 'Files', url: null }
  ];
  dupGroups = [
    [scanned[0], scanned[1]],
    [scanned[3], scanned[4]]
  ];
  selectedPaths.clear();
  updateStats();
  renderList();
  setStatus('Sample Demo loaded (6 items, 2 duplicate groups). Tap "Duplicate Files & Photos" tab to review!');
}
function updateStats() {
  const total = scanned.reduce((a,b)=>a+b.size,0);
  document.getElementById('stTotal').textContent = fmt(total);
  document.getElementById('stPhotos').textContent = scanned.filter(x=>x.cat==='Photos').length;
  document.getElementById('stVideos').textContent = scanned.filter(x=>x.cat==='Videos').length;
  document.getElementById('stApks').textContent = scanned.filter(x=>x.cat==='APKs').length;
  document.getElementById('stFiles').textContent = scanned.filter(x=>x.cat==='Files').length;
  document.getElementById('stDups').textContent = dupGroups.reduce((a,g)=>a+g.length-1,0);
}
function showTab(tab, el) {
  currentTab = tab;
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  renderList();
}
function toggleIdx(idx, checked) {
  const item = scanned[idx];
  if (!item) return;
  if (checked) selectedPaths.add(item.path); else selectedPaths.delete(item.path);
  document.getElementById('actionBar').style.display = selectedPaths.size ? 'block' : 'none';
}
function escapeHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function renderList() {
  const area = document.getElementById('listArea');
  if (!scanned.length) { area.textContent = 'No files scanned yet.'; return; }
  if (currentTab === 'dups') {
    if (!dupGroups.length) { area.textContent = 'No exact duplicate files or photos found in selection.'; return; }
    area.innerHTML = dupGroups.map((g, idx) => {
      return '<div style="margin-bottom:12px;padding:10px;border:1px solid #DCE6F5;border-radius:10px;">'
        + '<strong>Duplicate Group #' + (idx+1) + ' (' + g.length + ' copies • ' + fmt(g[0].size) + ' each)</strong>'
        + g.map((it, i) => rowHtml(it, i > 0)).join('') + '</div>';
    }).join('');
  } else {
    const items = (currentTab === 'all' ? scanned : scanned.filter(x=>x.cat===currentTab)).slice();
    items.sort((a,b)=>b.size-a.size);
    area.innerHTML = items.slice(0, 300).map(it => rowHtml(it, false)).join('') || 'No items in this category.';
  }
  document.getElementById('actionBar').style.display = selectedPaths.size ? 'block' : 'none';
}
function rowHtml(it, autoSelect) {
  if (autoSelect) selectedPaths.add(it.path);
  const idx = scanned.indexOf(it);
  const chk = selectedPaths.has(it.path) ? 'checked' : '';
  const thumb = it.url ? '<img src="' + it.url + '" alt="" />' : '';
  return '<div class="file-row"><div style="display:flex;align-items:center;gap:10px;">'
    + '<input type="checkbox" ' + chk + ' onchange="toggleIdx(' + idx + ', this.checked)" />'
    + thumb + '<div><div><strong>' + escapeHtml(it.name) + '</strong> <span class="badge">' + escapeHtml(it.cat) + '</span></div>'
    + '<div style="color:#64748B;font-size:12px;">' + escapeHtml(it.path) + '</div></div></div>'
    + '<div><strong>' + fmt(it.size) + '</strong></div></div>';
}
function requestDeletePermission() {
  const items = scanned.filter(x=>selectedPaths.has(x.path));
  const bytes = items.reduce((a,b)=>a+b.size,0);
  document.getElementById('permText').innerHTML =
    'You selected <strong>' + items.length + '</strong> file(s) totaling <strong>' + fmt(bytes) + '</strong>.<br><br>' +
    'Browser security prevents silent background deletion on Android; for full direct storage deletion on your phone, connect via USB File Transfer to <strong>S.D.PHONE CLEANER on Windows 11</strong>.';
  document.getElementById('permCheck').checked = false;
  document.getElementById('permModal').style.display = 'flex';
}
function closePerm() { document.getElementById('permModal').style.display = 'none'; }
function confirmDelete() {
  if (!document.getElementById('permCheck').checked) {
    alert('Permission checkbox is required first.');
    return;
  }
  scanned = scanned.filter(x=>!selectedPaths.has(x.path));
  selectedPaths.clear();
  closePerm();
  updateStats();
  renderList();
}
document.getElementById('picker').addEventListener('change', e => handleFiles(e.target.files));
document.getElementById('multiPicker').addEventListener('change', e => handleFiles(e.target.files));
</script>
</body>
</html>
"""


def build_portal_app(on_voice_query=None) -> FastAPI:
    api = FastAPI(title="S.D.PHONE CLEANER Portal")

    @api.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        return HTMLResponse(ANDROID_PWA_HTML)

    @api.get("/voice", response_class=HTMLResponse)
    def voice_mic_page(lang: str = "bn-IN") -> HTMLResponse:
        safe_lang = "".join(c for c in lang if c.isalnum() or c == "-") or "bn-IN"
        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/><title>S.D. AI Voice Mic</title>
<style>body{{font-family:Segoe UI,sans-serif;background:#061A40;color:#fff;text-align:center;padding:24px;}}
.card{{background:#fff;color:#0F172A;border-radius:16px;padding:20px;max-width:420px;margin:auto;}}
button{{background:#1A73E8;color:#fff;border:none;border-radius:10px;padding:12px 20px;font-weight:700;cursor:pointer;font-size:15px;}}
#st{{margin:14px 0;font-weight:700;color:#0B57D0;}}#tx{{margin-top:8px;font-size:14px;color:#334155;}}</style></head>
<body><div class="card"><h2>🎙️ S.D. AI Voice ({safe_lang})</h2>
<p>Speak naturally in Bengali, Hindi, or English — this streams directly to your desktop app.</p>
<button onclick="startMic()">🎙️ Listen Again</button>
<div id="st">Starting microphone...</div><div id="tx"></div></div>
<script>
const lang = "{safe_lang}";
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
function startMic() {{
  if (!SR) {{ document.getElementById('st').textContent = 'Web Speech not supported in this browser.'; return; }}
  const rec = new SR();
  rec.lang = lang;
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  document.getElementById('st').textContent = '🎙️ Listening (' + lang + ')... Speak now!';
  rec.onresult = async (ev) => {{
    const said = ev.results[0][0].transcript;
    document.getElementById('tx').textContent = 'Heard: "' + said + '"';
    document.getElementById('st').textContent = '✅ Sent to S.D.PHONE CLEANER!';
    await fetch('/api/voice-query', {{
      method: 'POST', headers: {{'Content-Type':'application/json'}},
      body: JSON.stringify({{text: said}})
    }});
  }};
  rec.onerror = (e) => {{ document.getElementById('st').textContent = 'Mic note: ' + e.error + ' — click Listen Again'; }};
  rec.start();
}}
setTimeout(startMic, 250);
</script></body></html>"""
        return HTMLResponse(html)

    @api.post("/api/voice-query")
    async def post_voice_query(payload: dict) -> dict:
        txt = str(payload.get("text", "")).strip()
        if txt and on_voice_query is not None:
            on_voice_query(txt)
        return {"ok": bool(txt), "text": txt}

    @api.get("/manifest.json")
    def manifest() -> dict:
        return {
            "name": "S.D.PHONE CLEANER",
            "short_name": "SD Cleaner",
            "start_url": "/",
            "display": "standalone",
            "background_color": "#FFFFFF",
            "theme_color": "#1A73E8",
        }

    @api.get("/download/windows")
    def download_windows_zip() -> StreamingResponse:
        data = create_windows_zip_bytes()
        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/zip",
            headers={
                "Content-Disposition": 'attachment; filename="SD_PHONE_CLEANER_Windows11.zip"'
            },
        )

    @api.get("/qr.png")
    def qr_code() -> Response:
        ip = get_local_lan_ip()
        return Response(content=make_qr_png_bytes(f"http://{ip}:8765/"), media_type="image/png")

    return api


class PortalServerThread:
    """Runs the local FastAPI download/PWA portal in a background daemon thread."""

    def __init__(self, host: str = "0.0.0.0", port: int = 8765, on_voice_query=None) -> None:
        self.host = host
        self.port = port
        self.on_voice_query = on_voice_query
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def url(self) -> str:
        return f"http://{get_local_lan_ip()}:{self.port}/"

    @property
    def local_voice_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/voice"

    @property
    def windows_download_url(self) -> str:
        return f"http://{get_local_lan_ip()}:{self.port}/download/windows"

    def _pick_free_port(self) -> int:
        for p in range(self.port, self.port + 12):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(("0.0.0.0", p))
                    return p
            except OSError:
                continue
        return self.port

    def start(self) -> str:
        if self.is_running:
            return self.url
        self.port = self._pick_free_port()
        app = build_portal_app(on_voice_query=self.on_voice_query)
        config = uvicorn.Config(
            app,
            host=self.host,
            port=self.port,
            log_config=None,
            access_log=False,
        )
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._server:
            self._server.should_exit = True
