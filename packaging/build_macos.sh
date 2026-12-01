#!/usr/bin/env bash
# Builds dist/CatPet.app and dist/CatPet-macOS.zip. Run from the repo root on a Mac.
set -euo pipefail
python3 -m pip install --upgrade pip pillow pyinstaller
python3 -m PyInstaller --noconfirm --clean --windowed \
  --name CatPet \
  --icon packaging/icon.png \
  --osx-bundle-identifier io.github.eldax23.catpet \
  --add-data "cats:cats" \
  start_catpet.pyw
# keep the menu bar / Dock clean: run as a background "agent" app
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" dist/CatPet.app/Contents/Info.plist
codesign --force --deep --sign - dist/CatPet.app      # ad-hoc signature (not notarized)
ditto -c -k --keepParent dist/CatPet.app dist/CatPet-macOS.zip
echo "Built dist/CatPet.app and dist/CatPet-macOS.zip"
