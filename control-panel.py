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
</style></head><body>
<header><h1>Art Computer</h1><p>Tap a piece to display it on the frame</p></header>
<div class="wrap">__CARDS__</div>
<div id="toast"></div>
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
        self._send(404, "not found")

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True

if __name__ == "__main__":
    print(f"Art Computer control panel on http://0.0.0.0:{PORT}")
    Server(("0.0.0.0", PORT), H).serve_forever()
