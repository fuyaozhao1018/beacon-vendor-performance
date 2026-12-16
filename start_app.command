#!/bin/zsh
set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"
if [ ! -x .venv/bin/python3 ]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python3 -c 'import fastapi, uvicorn, multipart, pypdf, openpyxl, pptx, pytesseract, PIL' >/dev/null 2>&1; then
  .venv/bin/python3 -m pip install -r requirements-web.txt
fi
(cd frontend && npm ci)
(cd frontend && npm run build)
.venv/bin/python3 -m uvicorn api:app --host 127.0.0.1 --port 8000 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT INT TERM
sleep 1
open http://127.0.0.1:8000 || true
wait $SERVER_PID
