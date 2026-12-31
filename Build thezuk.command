#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -z "${GITHUB_ACTIONS:-}" ]]; then
  export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
fi
if ! command -v python3.12 >/dev/null; then
  echo "Install Python 3.12 for macOS from https://www.python.org/downloads/release/python-31210/ and run this again."
  exit 1
fi
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
# Select wheels that can also run on macOS Sonoma.
wheels=$(mktemp -d)
.venv/bin/python -m pip download --platform "macosx_14_0_$(uname -m)" --only-binary=:all: -r requirements.txt -d "$wheels"
.venv/bin/python -m pip install --no-index --find-links "$wheels" -r requirements.txt
.venv/bin/python -m pip install --only-binary=:all: 'pyinstaller==6.22.3'
mkdir -p build/notices
cp -R licenses/. build/notices/
cp LICENSE build/notices/thezuk.txt
.venv/bin/python -c 'import pathlib, sysconfig, shutil; shutil.copyfile(pathlib.Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", "build/notices/Python.txt")'
.venv/bin/python -c 'import libtorrent, PySide6.QtWidgets'
.venv/bin/python -m PyInstaller --windowed --noconfirm --name thezuk \
  --osx-bundle-identifier app.thezuk.desktop --icon thezuk.icns \
  --add-data "fox.png:." --add-data "build/notices:Licenses" thezuk.py
.venv/bin/python - <<'PYTHON'
import plistlib
from pathlib import Path
path = Path("dist/thezuk.app/Contents/Info.plist")
info = plistlib.loads(path.read_bytes())
info.update(CFBundleShortVersionString="0.3.0", CFBundleVersion="3",
            LSMinimumSystemVersion="14.0",
            CFBundleURLTypes=[dict(CFBundleURLName="BitTorrent magnet link",
                                   CFBundleURLSchemes=["magnet"],
                                   LSHandlerRank="Alternate", CFBundleTypeRole="Viewer")])
path.write_bytes(plistlib.dumps(info))
PYTHON
codesign --force --deep --sign - dist/thezuk.app
codesign --verify --deep --strict dist/thezuk.app
echo "Built thezuk. Drag thezuk.app to Applications."
if [[ -z "${GITHUB_ACTIONS:-}" ]]; then
  open -R "$PWD/dist/thezuk.app"
fi
