#!/usr/bin/env python3
"""
Art Computer — home control panel.
Serves a phone-friendly page on the local network. Tapping a piece casts it
to the frame. The list of artworks is read fresh from artworks.json on every
page load, so newly published pieces appear without touching this file.
Open from any device on the same WiFi at:  http://<this-mac>:8080
"""
import http.server, socketserver, subprocess, os, json, urllib.parse, uuid, datetime, shutil

PORT = 8080
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "artworks.json")
WORK = os.path.join(HERE, ".playlists")
FF_CLI = os.path.expanduser("~/.npm-global/bin/ff-cli")

def load_manifest():
    with open(MANIFEST) as f:
        return json.load(f)

PAGE = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>Art Computer — Remote</title>
<style>
:root{--bg:#12100f;--card:#1e1a18;--ink:#f3e9e2;--dim:#a99e95;--line:#2e2a27}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--ink);
font-family:ui-rounded,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
header{padding:34px 20px 8px;text-align:center}h1{margin:0;font-size:26px;font-weight:650}
header p{margin:8px 0 0;color:var(--dim);font-size:14px}
.wrap{max-width:640px;margin:18px auto 40px;padding:0 16px;display:grid;gap:14px}
.tabs{max-width:608px;margin:18px auto 4px;padding:4px;display:grid;grid-template-columns:1fr 1fr;
gap:4px;background:#0b0a09;border:1px solid var(--line);border-radius:14px}
.tab-button{appearance:none;border:0;border-radius:10px;padding:11px 8px;background:transparent;
color:var(--dim);font:600 14px ui-rounded,-apple-system,"Segoe UI",Roboto,sans-serif}
.tab-button.active{background:var(--card);color:var(--ink)}
.tab-panel{display:none}.tab-panel.active{display:grid}
button.card{appearance:none;text-align:left;cursor:pointer;color:inherit;background:var(--card);
border:1px solid var(--line);border-radius:16px;padding:18px;display:flex;align-items:center;gap:16px;
transition:transform .12s ease,border-color .12s;width:100%}
button.card:active{transform:scale(.985)}button.card:hover{border-color:#4a423d}
button.card[disabled]{opacity:.55}
.dot{width:16px;height:16px;border-radius:50%;flex:0 0 auto}
.t{font-size:18px;font-weight:600;margin:0}.d{font-size:13px;color:var(--dim);margin:3px 0 0}
#toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);opacity:0;
background:#2a2521;border:1px solid var(--line);color:var(--ink);padding:12px 18px;border-radius:12px;
font-size:14px;transition:.25s;pointer-events:none;max-width:88%}
#toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
footer{text-align:center;color:var(--dim);font-size:12px;padding:0 20px 40px;line-height:1.6}
.vol{max-width:608px;margin:6px auto 22px;padding:16px 18px;background:var(--card);border:1px solid var(--line);border-radius:16px}
.vol-row{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.vol-label{font-size:15px;font-weight:600}.vol-val{font-size:14px;color:var(--dim);font-variant-numeric:tabular-nums}
input[type=range]{width:100%;accent-color:#f26a1b;height:28px}
</style></head><body>
<header><h1>Art Computer</h1><p>Tap a piece to display it on the frame</p></header>
<nav class="tabs" aria-label="Artwork source">
  <button class="tab-button active" data-tab="claude">Claude</button>
  <button class="tab-button" data-tab="codex">ArtwithCodex</button>
</nav>
<div id="claude" class="wrap tab-panel active">__CARDS__</div>
<div id="codex" class="wrap tab-panel"><p class="d">Loading private artworks…</p></div>
<div id="toast"></div>
<div class="vol">
  <div class="vol-row"><span class="vol-label">🔈 Frame volume</span><span class="vol-val" id="volVal">…</span></div>
  <input type="range" id="vol" min="0" max="100" step="1" value="0" aria-label="Frame volume">
</div>
<footer>Home remote · works on this WiFi while your Mac is on</footer>
<script>
let busy=false;
function toast(m,ok){const t=document.getElementById('toast');t.textContent=m;
t.style.borderColor=ok?'#3f6b3a':'#7d3a3a';t.classList.add('show');
clearTimeout(window._tt);window._tt=setTimeout(()=>t.classList.remove('show'),3600);}
async function cast(art,name){
  if(busy)return;busy=true;
  document.querySelectorAll('button.card').forEach(b=>b.disabled=true);
  toast('Sending "'+name+'" to the frame…',true);
  try{const r=await fetch('/cast?art='+encodeURIComponent(art));const j=await r.json();
    toast(j.ok?('Now playing: '+name):('Failed: '+(j.error||'unknown')),j.ok);}
  catch(e){toast('Could not reach the control panel',false);}
  finally{busy=false;document.querySelectorAll('button.card').forEach(b=>b.disabled=false);}
}
document.querySelectorAll('.tab-button').forEach(function(button){
  button.addEventListener('click',function(){
    document.querySelectorAll('.tab-button').forEach(function(b){b.classList.remove('active');});
    document.querySelectorAll('.tab-panel').forEach(function(p){p.classList.remove('active');});
    button.classList.add('active');
    document.getElementById(button.dataset.tab).classList.add('active');
  });
});
function codexCard(a){
  const button=document.createElement('button');button.className='card';
  const dot=document.createElement('span');dot.className='dot';dot.style.background=a.color||'#4c8f80';
  const text=document.createElement('span');
  const title=document.createElement('p');title.className='t';title.textContent=a.title||a.file;
  const blurb=document.createElement('p');blurb.className='d';
  blurb.textContent=a.blurb||'Private · served from this Mac';
  text.append(title,blurb);button.append(dot,text);
  button.addEventListener('click',function(){castCodex(a);});
  return button;
}
async function loadCodex(){
  const panel=document.getElementById('codex');
  try{
    const base='http://'+location.hostname+':8765';
    const r=await fetch(base+'/health');const j=await r.json();
    panel.textContent='';
    (j.artworks||[]).forEach(function(a){panel.appendChild(codexCard(a));});
    if(!j.artworks||!j.artworks.length)panel.innerHTML='<p class="d">No private artworks yet.</p>';
  }catch(e){panel.innerHTML='<p class="d">Private ArtwithCodex service is unavailable.</p>';}
}
async function castCodex(a){
  if(busy)return;busy=true;
  document.querySelectorAll('button.card').forEach(function(b){b.disabled=true;});
  toast('Sending "'+(a.title||a.file)+'" to the frame…',true);
  try{
    const base='http://'+location.hostname+':8765';
    const q=new URLSearchParams({
      file:a.file,title:a.title||a.file,background:a.background||'#07110d'
    });
    const r=await fetch(base+'/cast?'+q);const j=await r.json();
    toast(j.ok?('Now playing: '+(a.title||a.file)):('Failed: '+(j.error||'unknown')),j.ok);
  }catch(e){toast('Could not reach the private ArtwithCodex service',false);}
  finally{busy=false;document.querySelectorAll('button.card').forEach(function(b){b.disabled=false;});}
}
loadCodex();
// ---- frame volume slider ----
(function(){
  const s=document.getElementById('vol'), v=document.getElementById('volVal');
  let timer=null, pending=null;
  fetch('/volume').then(r=>r.json()).then(j=>{ if(j.ok&&j.volume!=null){s.value=j.volume;v.textContent=j.volume+'%';} else v.textContent='—'; }).catch(()=>{v.textContent='—';});
  s.addEventListener('input',()=>{ v.textContent=s.value+'%'; pending=s.value; clearTimeout(timer);
    timer=setTimeout(async()=>{ try{const r=await fetch('/volume?percent='+pending);const j=await r.json();
      if(!j.ok) toast('Could not set volume — is the frame awake?',false);}catch(e){toast('Could not reach the control panel',false);} },220); });
})();
</script></body></html>"""

def render():
    m = load_manifest()
    cards = []
    for a in m["artworks"]:
        key = a["key"].replace("'", "")
        title = a["title"].replace("'", "&#39;")
        cards.append(
            f'<button class="card" onclick="cast(\'{key}\',\'{title}\')">'
            f'<span class="dot" style="background:{a.get("color","#888")}"></span>'
            f'<span><p class="t">{a["title"]}</p><p class="d">{a.get("blurb","")}</p></span></button>'
        )
    if not cards:
        cards = ['<p style="color:#a99e95;text-align:center">No artworks in artworks.json yet.</p>']
    return PAGE.replace("__CARDS__", "\n".join(cards))

def cast_art(key):
    """Build, sign and send a DP-1 playlist for one artwork. Returns (ok, message)."""
    m = load_manifest()
    art = next((a for a in m["artworks"] if a["key"] == key), None)
    if not art:
        return False, "unknown piece"
    os.makedirs(WORK, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    stamp = int(datetime.datetime.now().timestamp())
    playlist = {
        "dpVersion": "1.1.0",
        "id": str(uuid.uuid4()),
        "title": art["title"],
        "created": now,
        "items": [{
            "id": str(uuid.uuid4()),
            "source": f'{m["base"]}/{art["file"]}?v={stamp}',
            "duration": 0, "license": "open", "created": now, "title": art["title"]
        }],
        "defaults": {
            "display": {"scaling": "fit", "background": art.get("background", "#000000"), "margin": 0},
            "license": "open", "duration": 0
        },
        "slug": art["key"]
    }
    path = os.path.join(WORK, f'{art["key"]}.json')
    with open(path, "w") as f:
        json.dump(playlist, f, indent=2)
    env = dict(os.environ, PATH=os.path.expanduser("~/.npm-global/bin") + ":/usr/local/bin:/usr/bin:/bin")
    try:
        s = subprocess.run([FF_CLI, "sign", path], capture_output=True, text=True, timeout=30, env=env)
        if s.returncode != 0:
            return False, ("sign failed: " + (s.stderr or s.stdout))[-300:]
        p = subprocess.run([FF_CLI, "play", path, "-d", m["device"]],
                           capture_output=True, text=True, timeout=45, env=env)
        ok = p.returncode == 0 and "Playing" in p.stdout
        return ok, "" if ok else (p.stderr or p.stdout)[-300:]
    except Exception as e:
        return False, str(e)

# ---- device volume (the frame's own system volume; affects every artwork) ----
FF_CONFIG = os.path.expanduser("~/.config/ff-cli/config.json")
def device_host():
    try:
        c = json.load(open(FF_CONFIG))
        return c["ff1Devices"]["devices"][0]["host"].rstrip("/")
    except Exception:
        return None

def device_cmd(command, request):
    """POST a command to the frame's local control API; returns parsed JSON or None."""
    import urllib.request
    host = device_host()
    if not host:
        return None
    req = urllib.request.Request(f"{host}/api/cast",
        data=json.dumps({"command": command, "request": request}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception:
        return None

def get_volume():
    d = device_cmd("getDeviceStatus", {})
    return None if not d else d.get("volume")

def set_volume(percent):
    percent = max(0, min(100, int(percent)))
    d = device_cmd("setVolume", {"percent": percent})   # field verified against the device
    return bool(d and d.get("ok")), percent

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path in ("/", "/index.html"):
            try: self._send(200, render())
            except Exception as e: self._send(500, f"Manifest error: {e}")
            return
        if u.path == "/cast":
            key = urllib.parse.parse_qs(u.query).get("art", [""])[0]
            ok, err = cast_art(key)
            self._send(200, json.dumps({"ok": ok, "error": err}), "application/json")
            return
        if u.path == "/volume":
            q = urllib.parse.parse_qs(u.query)
            if "percent" in q:
                ok, pct = set_volume(q["percent"][0])
                self._send(200, json.dumps({"ok": ok, "volume": pct}), "application/json")
            else:
                v = get_volume()
                self._send(200, json.dumps({"ok": v is not None, "volume": v}), "application/json")
            return
        self._send(404, "not found")

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True

if __name__ == "__main__":
    print(f"Art Computer control panel on http://0.0.0.0:{PORT}")
    Server(("0.0.0.0", PORT), H).serve_forever()
