@echo off
REM Builds dist\CatPet.exe (single file, no console). Run from the repo root on Windows.
python -m pip install --upgrade pip pillow pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name CatPet ^
  --icon packaging\icon.ico ^
  --add-data "assets;assets" ^
  start_catpet.pyw || exit /b 1
echo.
echo Built dist\CatPet.exe
