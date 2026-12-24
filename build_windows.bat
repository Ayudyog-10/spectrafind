@echo off
REM Build SpectraFind for Windows: dist\SpectraFind\ (app folder) and dist\SpectraFind-Setup-Windows.exe (installer).
REM Run from the project root in a Python 3.12 venv:  pip install -r requirement.txt pyinstaller
REM Needs Inno Setup 6 (iscc.exe on PATH) for the installer: https://jrsoftware.org/isinfo.php
if not exist license_public_key.pem (
  echo license_public_key.pem is missing. Run: python tools\make_license_keys.py
  exit /b 1
)
python -c "import sys; from config.license_config import DEFAULT_LICENSE_SERVER_URL as u; sys.exit(0 if u.endswith('/exec') else 1)"
if errorlevel 1 (
  echo DEFAULT_LICENSE_SERVER_URL is not set in config\license_config.py. Paste the Apps Script /exec URL first.
  exit /b 1
)
pyinstaller --noconfirm --clean packaging\spectrafind.spec || exit /b 1
iscc packaging\windows\SpectraFind.iss || exit /b 1
echo Built dist\SpectraFind-Setup-Windows.exe
