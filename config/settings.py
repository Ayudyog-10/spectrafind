# config/settings.py
# ═══════════════════════════════════════════════════════════════════════
# System-level settings: DPI awareness, asset paths, Windows integration
# ═══════════════════════════════════════════════════════════════════════

import os
import sys
import ctypes


def get_asset_path(name: str) -> str:
    """Return a path that works in dev, PyInstaller, and Nuitka onefile."""
    # PyInstaller stores assets in sys._MEIPASS
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, name)
    
    # Nuitka onefile/standalone: try __file__ directory first
    # Use the project root (parent of config/)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(base, name)
    if os.path.exists(candidate):
        return candidate
    
    # Fallback: try the directory of the exe (sys.argv[0])
    exe_base = os.path.dirname(os.path.abspath(sys.argv[0]))
    candidate2 = os.path.join(exe_base, name)
    if os.path.exists(candidate2):
        return candidate2
    
    # Default: return project-root-based path (original behavior)
    return os.path.join(base, name)


def make_dpi_unaware():
    """Forces the application to ignore Windows display scaling (DPI)."""
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(0)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def set_appusermodel_id(app_id: str) -> None:
    """Set the Windows AppUserModelID so taskbar grouping/pinning works."""
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass
