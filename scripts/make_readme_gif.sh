#!/usr/bin/env bash
# Render docs/andon.gif from real runs: line stopped -> human decides A-3.1 -> each repair flips a lamp.
# Needs: an Andon board serving examples/cityhall (cd examples/cityhall && kaizentic andon --no-browser),
# Google Chrome (headless screenshots) and ffmpeg. Repairs replay the committed model cache (no network).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
URL="${URL:-http://127.0.0.1:8765/}"
FRAMES="$(mktemp -d)"
export KAIZENTIC_PROVIDER=replay
cd "$REPO/examples/cityhall"

shot() {  # shot <name> <seconds to hold>
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-prefers-reduced-motion --window-size=1920,1080 \
    --virtual-time-budget=5000 --screenshot="$FRAMES/$1.png" "$URL" >/dev/null 2>&1
  echo "file '$FRAMES/$1.png'" >> "$FRAMES/list.txt"
  echo "duration $2" >> "$FRAMES/list.txt"
}

cp checker.agent.py checker.py
rm -rf .kaizentic/decisions.json .kaizentic/kaizen.jsonl .kaizentic/repairs .kaizentic/repairs.json \
       .kaizentic/backup .kaizentic/hook_state.json .kaizentic/hook_snapshot spec.clarifications.md
kaizentic check >/dev/null || true
shot 1-stopped 3.0
kaizentic decide A-3.1 --keep 1 --note "Corner lots add 10 percentage points to the coverage limit (R1: 50% -> 60%)." >/dev/null
kaizentic check >/dev/null || true
shot 2-decided 2.0
n=3
for c in A-3.1 A-5.1 A-6.1 A-8.1; do
  kaizentic repair --clause "$c" >/dev/null || true
  kaizentic check >/dev/null || true
  shot "$n-fixed-$c" 1.4
  n=$((n + 1))
done
shot "$n-running" 3.0
echo "file '$FRAMES/$n-running.png'" >> "$FRAMES/list.txt"   # concat demuxer needs the last frame twice

mkdir -p "$REPO/docs"
ffmpeg -y -loglevel error -f concat -safe 0 -i "$FRAMES/list.txt" \
  -vf "fps=10,scale=1280:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer" \
  "$REPO/docs/andon.gif"
cp "$FRAMES/1-stopped.png" "$REPO/docs/andon-stopped.png"
cp "$FRAMES/$n-running.png" "$REPO/docs/andon-running.png"
# leave the example as the demo starts: agent checker, nothing decided
cp checker.agent.py checker.py
rm -rf .kaizentic/decisions.json spec.clarifications.md .kaizentic/backup
echo "wrote docs/andon.gif ($(du -h "$REPO/docs/andon.gif" | cut -f1)) from $FRAMES"
