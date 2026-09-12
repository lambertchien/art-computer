#!/bin/bash
# publish-art.sh — publish a finished artwork end-to-end.
#
#   1. copies the HTML (+ any images) into ~/Documents/ArtComputer
#   2. registers it in artworks.json (so the phone remote shows it)
#   3. commits + pushes to GitHub Pages (so it plays with the Mac off)
#   4. reloads the control panel
#
# Usage:
#   ./publish-art.sh --file <path.html> --key <short-name> --title "Nice Title" \
#                    [--blurb "one line"] [--bg "#000000"] [--color "#888888"] \
#                    [--image <path.jpg> ...] [--no-cast]
#
# Example:
#   ./publish-art.sh --file /tmp/sunset.html --key sunset --title "Sunset Study" \
#                    --blurb "Slow light over the bay" --bg "#101020" --image /tmp/bay.jpg

set -euo pipefail
export PATH="$HOME/.npm-global/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

DIR="$HOME/Documents/ArtComputer"
APP="$HOME/Library/Application Support/ArtComputer"
MANIFEST="$DIR/artworks.json"
PLIST="$HOME/Library/LaunchAgents/com.lambert.artcomputer-panel.plist"

FILE=""; KEY=""; TITLE=""; BLURB=""; BG="#000000"; COLOR="#8a8a8a"; NOCAST=0
IMAGES=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --file)  FILE="$2"; shift 2 ;;
    --key)   KEY="$2"; shift 2 ;;
    --title) TITLE="$2"; shift 2 ;;
    --blurb) BLURB="$2"; shift 2 ;;
    --bg)    BG="$2"; shift 2 ;;
    --color) COLOR="$2"; shift 2 ;;
    --image) IMAGES+=("$2"); shift 2 ;;
    --no-cast) NOCAST=1; shift ;;
    *) echo "Unknown option: $1"; exit 2 ;;
  esac
done

[[ -z "$FILE" || -z "$KEY" || -z "$TITLE" ]] && { echo "Need --file, --key and --title"; exit 2; }
[[ ! -f "$FILE" ]] && { echo "No such file: $FILE"; exit 1; }
[[ ! "$KEY" =~ ^[a-z0-9-]+$ ]] && { echo "--key must be lowercase letters/numbers/dashes"; exit 2; }

BASENAME="${KEY}.html"

echo "→ copying artwork into $DIR"
cp "$FILE" "$DIR/$BASENAME"
for img in "${IMAGES[@]:-}"; do
  [[ -n "${img:-}" && -f "$img" ]] && { cp "$img" "$DIR/"; echo "  + $(basename "$img")"; }
done

echo "→ registering in artworks.json"
KEY="$KEY" TITLE="$TITLE" BLURB="$BLURB" BG="$BG" COLOR="$COLOR" FILEB="$BASENAME" \
MANIFEST="$MANIFEST" /usr/bin/python3 - <<'PY'
import json, os
p = os.environ["MANIFEST"]
with open(p) as f: m = json.load(f)
key = os.environ["KEY"]
entry = {
    "key": key,
    "file": os.environ["FILEB"],
    "title": os.environ["TITLE"],
    "blurb": os.environ.get("BLURB",""),
    "background": os.environ.get("BG","#000000"),
    "color": os.environ.get("COLOR","#8a8a8a"),
}
arts = [a for a in m["artworks"] if a["key"] != key]
arts.append(entry)
m["artworks"] = arts
with open(p,"w") as f: json.dump(m, f, indent=2); f.write("\n")
print(f"   {len(arts)} artworks registered")
PY

echo "→ pushing to GitHub Pages"
cd "$DIR"
git add -A
if git diff --cached --quiet; then
  echo "   (nothing new to commit)"
else
  git -c user.email="lambertchien@gmail.com" -c user.name="Lambert Chien" \
      commit -q -m "Publish artwork: $TITLE"
fi
git push -q origin main && echo "   pushed"

echo "→ syncing control panel"
cp "$DIR/control-panel.py" "$APP/control-panel.py"
cp "$DIR/artworks.json"   "$APP/artworks.json"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
sleep 2
if curl -s -o /dev/null -m 5 "http://127.0.0.1:8080/"; then
  echo "   control panel reloaded"
else
  echo "   ! control panel did not respond — check $APP/.panel.log"
fi

URL="$(/usr/bin/python3 -c "import json;print(json.load(open('$MANIFEST'))['base'])")/$BASENAME"
echo
echo "✓ Published: $TITLE"
echo "  Online:  $URL"
echo "  Remote:  http://$(scutil --get LocalHostName).local:8080"

# GitHub Pages needs to rebuild before it serves what we just pushed. An
# HTTP 200 isn't enough — when UPDATING an existing piece the old version
# also returns 200 — so compare the served bytes to the local file and
# wait until they match. Casting too early makes the frame load (and
# cache) a 404 or the stale version.
echo "→ waiting for GitHub Pages to serve this exact version"
LOCAL_SUM=$(/sbin/md5 -q "$DIR/$BASENAME")
LIVE=0
for i in $(seq 1 40); do
  REMOTE_SUM=$(curl -s "$URL?nocache=$RANDOM$RANDOM" | /sbin/md5 -q)
  if [[ "$REMOTE_SUM" == "$LOCAL_SUM" ]]; then
    LIVE=1; echo "   live after ~$((i*5))s"; break
  fi
  sleep 5
done
[[ "$LIVE" -eq 0 ]] && echo "   ! new version not served after ~200s — try casting again shortly"

if [[ "$NOCAST" -eq 0 ]]; then
  echo
  if [[ "$LIVE" -eq 1 ]]; then
    echo "→ casting it to the frame now"
    curl -s "http://127.0.0.1:8080/cast?art=$KEY" || true
    echo
  else
    echo "→ skipping cast (not served yet); once live, tap it in the remote"
  fi
fi
