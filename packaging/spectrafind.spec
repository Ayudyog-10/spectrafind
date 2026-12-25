# PyInstaller build for SpectraFind (Windows and macOS). Run from the project root:
#   pyinstaller --noconfirm packaging/spectrafind.spec
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = os.path.abspath(".")
VERSION = os.environ.get("SPECTRAFIND_VERSION", "3.18.0")

datas = [(os.path.join(ROOT, f), ".") for f in ("LOGO.ico", "LOGO.png", "wavelength_real.xlsx", "EULA.txt", "LICENSE", "NOTICE")]
if os.path.exists(os.path.join(ROOT, "license_public_key.pem")):
    datas.append((os.path.join(ROOT, "license_public_key.pem"), "."))
datas += collect_data_files("xgboost") + collect_data_files("tkinterdnd2") + collect_data_files("skops") + collect_data_files("reportlab")
datas += collect_data_files("matplotlib", includes=["mpl-data/**"])

binaries = collect_dynamic_libs("xgboost")
no_tests = lambda name: ".tests" not in name and not name.endswith(".conftest")
hidden = (collect_submodules("keyring.backends") + collect_submodules("sklearn", filter=no_tests) + collect_submodules("skops", filter=no_tests)
          + collect_submodules("core") + collect_submodules("ui") + collect_submodules("auth")
          + ["scipy.io", "scipy.special.cython_special", "xgboost", "pydantic", "tkinterdnd2", "tksheet", "PIL._tkinter_finder",
             "matplotlib.backends.backend_tkagg", "openpyxl", "docx",
             # skops/io/old has no __init__.py, so collect_submodules misses it; skops imports these at start-up
             "skops.io.old._general_v0", "skops.io.old._numpy_v0", "skops.io.old._numpy_v1"])

a = Analysis([os.path.join(ROOT, "main.py")], pathex=[ROOT], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=["pytest", "IPython", "notebook", "PyQt5", "PySide6"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SpectraFind", console=False,
          icon=os.path.join(ROOT, "LOGO.ico") if sys.platform == "win32" else None,
          version=os.path.join(ROOT, "packaging", "windows", "version_info.txt") if sys.platform == "win32" else None)
coll = COLLECT(exe, a.binaries, a.datas, name="SpectraFind")

if sys.platform == "darwin":
    icns = os.path.join(ROOT, "packaging", "macos", "SpectraFind.icns")
    app = BUNDLE(coll, name="SpectraFind.app", icon=icns if os.path.exists(icns) else None,
                 bundle_identifier="com.ayudyog.spectrafind",
                 info_plist={"CFBundleName": "SpectraFind", "CFBundleDisplayName": "SpectraFind",
                             "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION,
                             "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "12.0",
                             "NSHumanReadableCopyright": "© 2026 Ayudyog Private Limited. SpectraFind is a trademark "
                                                         "of Ayudyog Private Limited."})
