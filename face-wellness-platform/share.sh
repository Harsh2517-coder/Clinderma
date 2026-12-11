#!/bin/zsh
# Share FaceVeda publicly for free: starts the app (if needed), keeps the Mac awake, opens a Cloudflare quick tunnel.
# Run: ./share.sh   Stop: Ctrl+C.  The public link is printed below and changes each run.
cd "$(dirname "$0")"
if ! lsof -nP -iTCP:7890 -sTCP:LISTEN >/dev/null 2>&1; then
  python3 app.py & APP=$!
  until curl -s -o /dev/null http://127.0.0.1:7890; do sleep 1; done
fi
trap '[ -n "$APP" ] && kill $APP 2>/dev/null' EXIT
caffeinate -dis cloudflared tunnel --url http://127.0.0.1:7890
