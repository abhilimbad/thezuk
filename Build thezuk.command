#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3.12 >/dev/null; then
  echo "Install Python 3.12 for macOS from https://www.python.org/downloads/release/python-31210/ and run this again."
  exit 1
fi
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt 'pyinstaller==6.22.3'
.venv/bin/python -c 'import libtorrent, PySide6.QtWidgets'
.venv/bin/python -m PyInstaller --windowed --noconfirm --name thezuk \
  --osx-bundle-identifier app.thezuk.desktop --icon thezuk.icns \
  --add-data "fox.png:." thezuk.py
codesign --verify --deep --strict dist/thezuk.app
echo "Built thezuk. Drag thezuk.app to Applications."
open -R "$PWD/dist/thezuk.app"
