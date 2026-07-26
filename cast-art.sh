#!/bin/bash
# Cast one of the Art Computer pieces (hosted on GitHub Pages) to the frame.
# Usage: ./cast-art.sh <tidework|giverny|river|muse>
set -euo pipefail

export PATH="$HOME/.npm-global/bin:/usr/local/bin:/usr/bin:/bin"
BASE="https://lambertchien.github.io/art-computer"
DEVICE="Art Computer"
WORK="$HOME/Documents/ArtComputer/.playlists"
mkdir -p "$WORK"

case "${1:-}" in
  tidework) FILE="tidework.html";     TITLE="Tidework";                 SLUG="tidework"; BG="#05060a" ;;
  giverny)  FILE="giverny.html";      TITLE="Giverny, Adrift";          SLUG="giverny";  BG="#1c2b2a" ;;
  river)    FILE="current-river.html";TITLE="Current";                  SLUG="current";  BG="#0a1614" ;;
  muse)     FILE="rose-muse.html";    TITLE="Rose Muse at the Table";   SLUG="rose-muse";BG="#e9a6b4" ;;
  *) echo "Usage: $0 <tidework|giverny|river|muse>"; exit 2 ;;
esac

UUID() { /usr/bin/uuidgen | /usr/bin/tr 'A-Z' 'a-z'; }
NOW=$(date -u +"%Y-%m-%dT%H:%M:%S.000Z")
STAMP=$(date +%s)
PL="$WORK/${SLUG}.json"

cat > "$PL" <<JSON
{
  "dpVersion": "1.1.0",
  "id": "$(UUID)",
  "title": "$TITLE",
  "created": "$NOW",
  "items": [
    { "id": "$(UUID)", "source": "$BASE/$FILE?v=$STAMP", "duration": 0, "license": "open", "created": "$NOW", "title": "$TITLE" }
  ],
  "defaults": { "display": { "scaling": "fit", "background": "$BG", "margin": 0 }, "license": "open", "duration": 0 },
  "slug": "$SLUG"
}
JSON

ff-cli sign "$PL" >/dev/null
ff-cli play "$PL" -d "$DEVICE"
