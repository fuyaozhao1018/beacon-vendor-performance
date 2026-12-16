#!/bin/zsh
set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"
if [ ! -x .venv/bin/python3 ]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python3 -c 'import streamlit, pypdf, openpyxl, pptx, altair, pandas, pytesseract, PIL' >/dev/null 2>&1; then
  .venv/bin/python3 -m pip install -r requirements.txt
fi
exec .venv/bin/python3 -m streamlit run app.py --server.address 127.0.0.1
