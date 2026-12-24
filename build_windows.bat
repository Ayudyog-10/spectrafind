@echo off
REM Build SpectraFind as a single Windows .exe with Nuitka.
REM Run from the project root in a venv with: pip install -r requirement.txt nuitka
REM Output: dist\SpectraFind.exe  (upload this to Google Drive)

if not exist license_public_key.pem (
  echo license_public_key.pem is missing. Run: python tools\make_license_keys.py
  exit /b 1
)
python -c "import sys; from config.license_config import DEFAULT_LICENSE_SERVER_URL as u; sys.exit(0 if u.endswith('/exec') else 1)"
if errorlevel 1 (
  echo DEFAULT_LICENSE_SERVER_URL is not set in config\license_config.py. Paste the Apps Script /exec URL first.
  exit /b 1
)

python -m nuitka main.py ^
  --onefile ^
  --windows-console-mode=disable ^
  --enable-plugin=tk-inter ^
  --windows-icon-from-ico=LOGO.ico ^
  --include-data-files=LOGO.ico=LOGO.ico ^
  --include-data-files=LOGO.png=LOGO.png ^
  --include-data-files=wavelength_real.xlsx=wavelength_real.xlsx ^
  --include-data-files=license_public_key.pem=license_public_key.pem ^
  --include-package=auth --include-package=config --include-package=ui --include-package=core --include-package=skops ^
  --company-name="Ayudyog Pvt Ltd" --product-name="SpectraFind" ^
  --file-version=3.16.0.0 --product-version=3.16.0.0 ^
  --output-dir=dist --output-filename=SpectraFind.exe ^
  --assume-yes-for-downloads
