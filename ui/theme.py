# ui/theme.py
# ═══════════════════════════════════════════════════════════════
# SpectraFind theme, following the METASPEQ Studio "Spectrum UI" design language:
# soft grey-blue background, white cards with fine borders, one indigo brand colour, muted secondary text,
# green / amber / red only for status. The tabs keep their layout code: install() gives them a themed `tk`
# whose widgets translate the old colours and fonts to these tokens, a flat button that shows its colours on
# macOS as well as Windows, and remaps the colours given to ttk styles.
# ═══════════════════════════════════════════════════════════════

import colorsys
import re
import sys
import types
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont

# ---- tokens (light), from METASPEQ Studio globals.css ----
BG = "#F6F7FB"
SURFACE = "#FFFFFF"
RAISED = "#F1F3F9"
LINE = "#DEE2EE"
INK = "#111827"
MUTE = "#646E84"
BRAND = "#6366F1"
BRAND_DARK = "#4F46E5"
BRAND_TEXT = "#4F46E5"
BRAND_TINT = "#EEF0FE"
BRAND_LINE = "#C7C9F9"
ACCENT = "#06B6D4"
OK = "#059669"
OK_TINT = "#ECFDF5"
WARN = "#D97706"
WARN_TEXT = "#B45309"
WARN_TINT = "#FFFBEB"
BAD = "#DC2626"
BAD_TINT = "#FEF2F2"
DEEP = "#111827"          # where legacy code used a dark panel background
DISABLED = "#A3AAB9"
DOT = "#B8BECC"
DANGER_LINE = "#F5C2C2"
TEAL_TEXT = "#0E7490"
MODE = "light"
SPECTRUM = ("#7C3AED", "#2563EB", "#06B6D4", "#10B981", "#EAB308", "#F97316")
SERIES = ["#6366F1", "#06B6D4", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#0EA5E9", "#84CC16", "#EC4899", "#64748B"]

_TOKENS = ("BG", "SURFACE", "RAISED", "LINE", "INK", "MUTE", "BRAND", "BRAND_DARK", "BRAND_TEXT", "BRAND_TINT",
           "BRAND_LINE", "ACCENT", "OK", "OK_TINT", "WARN", "WARN_TEXT", "WARN_TINT", "BAD", "BAD_TINT", "DEEP",
           "DISABLED", "DOT", "DANGER_LINE", "TEAL_TEXT")
LIGHT = {k: globals()[k] for k in _TOKENS}
# METASPEQ Studio dark theme (globals.css [data-theme="dark"]); buttons keep indigo 500 for white-text contrast
DARK = dict(BG="#080A12", SURFACE="#0F121E", RAISED="#161A2A", LINE="#282E46", INK="#E8ECF8", MUTE="#8A94B0",
            BRAND="#6366F1", BRAND_DARK="#818CF8", BRAND_TEXT="#A5B4FC", BRAND_TINT="#1C2042", BRAND_LINE="#3D428A",
            ACCENT="#22D3EE", OK="#34D399", OK_TINT="#0B2A22", WARN="#FBBF24", WARN_TEXT="#FBBF24", WARN_TINT="#2A2110",
            BAD="#F87171", BAD_TINT="#2C1418", DEEP="#161A2A", DISABLED="#5A6380", DOT="#4A5270",
            DANGER_LINE="#5B2A30", TEAL_TEXT="#22D3EE")
MODES = ("light", "dark", "system")


def system_prefers_dark():
    """macOS and Windows appearance setting; False when it cannot be read."""
    try:
        if sys.platform == "darwin":
            import subprocess
            out = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True,
                                 timeout=3)
            return out.stdout.strip().lower() == "dark"
        if sys.platform == "win32":
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:                                    # noqa: BLE001
        pass
    return False


def set_mode(mode):
    """Switch the palette ('light', 'dark' or 'system'). Call before the window is built."""
    global MODE, KINDS
    effective = ("dark" if system_prefers_dark() else "light") if mode == "system" else mode
    globals().update(DARK if effective == "dark" else LIGHT)
    MODE = effective
    KINDS = _kinds() if "_kinds" in globals() else None
    _cache.clear()
    return effective


def _settings_path():
    from config.license_config import licence_dir
    return licence_dir() / "settings.json"


def load_preference():
    import json
    try:
        return json.loads(_settings_path().read_text()).get("theme", "light")
    except Exception:                                    # noqa: BLE001
        return "light"


def save_preference(mode):
    import json
    p = _settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(p.read_text())
    except Exception:                                    # noqa: BLE001
        data = {}
    data["theme"] = mode
    p.write_text(json.dumps(data, indent=2))


UI_FAMILY = "Segoe UI"
MONO_FAMILY = "Consolas"
_SANS = {"arial", "helvetica", "segoe ui", "verdana", "calibri", "tahoma", "sans-serif", "dejavu sans",
         "segoe ui semibold", "trebuchet ms", "times new roman", "times"}
_MONO = {"consolas", "courier", "courier new", "monaco", "menlo", "lucida console"}

_root = None
_cache = {}


def font(size=10, weight="normal", mono=False):
    return (MONO_FAMILY if mono else UI_FAMILY, size, weight)


# ═══════════════════════════════ colour mapping ═══════════════════════════════
def _rgb(colour):
    if not isinstance(colour, str) or not colour or _root is None:
        return None
    try:
        r, g, b = _root.winfo_rgb(colour)
    except tk.TclError:
        return None
    return r / 65535, g / 65535, b / 65535


def _hue_family(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h *= 360
    if h < 18 or h >= 335:
        return "red"
    if h < 50:
        return "orange"
    if h < 70:
        return "yellow"
    if h < 165:
        return "green"
    if h < 200:
        return "teal"
    if h < 255:
        return "blue"
    return "purple"


def tone(colour, role="bg"):
    """Map a legacy colour to a theme token. role: bg, fg or border."""
    key = (colour, role)
    if key in _cache:
        return _cache[key]
    c = _rgb(colour)
    if c is None:
        return colour
    r, g, b = c
    chroma = max(c) - min(c)
    light = (max(c) + min(c)) / 2
    fam = _hue_family(r, g, b)
    if role == "border":
        out = LINE if light > 0.35 or chroma < 0.08 else BRAND_LINE
    elif role == "fg":
        if chroma < 0.17:          # slate greys (#64748B, #5B6B7B) are text greys, not brand colours
            out = INK if light < 0.3 else MUTE if light < 0.78 else "#FFFFFF"
        else:
            out = {"red": BAD, "orange": WARN_TEXT, "yellow": WARN_TEXT, "green": OK, "teal": TEAL_TEXT}.get(fam, BRAND_TEXT)
    else:  # background
        if chroma < 0.07:
            out = SURFACE if light >= 0.985 else BG if light >= 0.72 else DEEP if light < 0.3 else MUTE
        elif light >= 0.86:
            out = {"red": BAD_TINT, "orange": WARN_TINT, "yellow": WARN_TINT, "green": OK_TINT}.get(fam, RAISED)
        else:
            out = {"red": BAD, "orange": WARN, "yellow": WARN, "green": OK, "teal": ACCENT}.get(fam, BRAND)
    _cache[key] = out
    return out


def is_light(colour):
    c = _rgb(colour)
    return c is None or (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) > 0.6


def map_font(f):
    """Swap legacy font families for the UI / mono families, keeping size and weight."""
    if isinstance(f, (tuple, list)) and f:
        fam = str(f[0]).lower()
        if fam in _SANS:
            return (UI_FAMILY,) + tuple(f[1:])
        if fam in _MONO:
            return (MONO_FAMILY,) + tuple(f[1:])
        return f
    if isinstance(f, str) and f and not f.startswith("Tk"):
        m = re.match(r"^\{?([A-Za-z][A-Za-z ]*?)\}?\s+(-?\d+)(.*)$", f)
        if m and m.group(1).lower() in (_SANS | _MONO):
            fam = MONO_FAMILY if m.group(1).lower() in _MONO else UI_FAMILY
            return (fam, int(m.group(2))) + tuple(m.group(3).split())
    return f


_EMOJI = re.compile("^[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF ]+(?=\\S)")


def clean_text(t):
    """Drop decorative leading emoji ('🚀 Build PLS' -> 'Build PLS'); keep ▶ + − × and similar marks."""
    if not isinstance(t, str):
        return t
    if t.startswith("⊞ "):
        t = "+ " + t[2:]
    stripped = _EMOJI.sub("", t)
    return stripped if stripped.strip() else t


_BG_KEYS = ("bg", "background", "activebackground", "selectcolor", "disabledbackground", "readonlybackground",
            "insertbackground")
_FG_KEYS = ("fg", "foreground", "activeforeground", "disabledforeground")
_BORDER_KEYS = ("highlightbackground", "highlightcolor")


def _remap(kw, cls_name=""):
    bg_given = kw.get("bg", kw.get("background"))
    for k in list(kw):
        v = kw[k]
        if k in _BG_KEYS and k != "insertbackground":
            kw[k] = tone(v, "bg")
        elif k in _FG_KEYS:
            kw[k] = tone(v, "fg")
        elif k in _BORDER_KEYS:
            kw[k] = tone(v, "border")
        elif k == "font":
            kw[k] = map_font(v)
        elif k == "text" and cls_name in ("Label", "LabelFrame", "Checkbutton", "Radiobutton"):
            kw[k] = clean_text(v)
    # Studio headings are ink, not brand-coloured: keep brand text for small labels only
    f = kw.get("font")
    if isinstance(f, tuple) and len(f) > 1 and kw.get("fg", kw.get("foreground")) == BRAND_TEXT:
        try:
            if int(f[1]) >= 11:
                kw["fg" if "fg" in kw else "foreground"] = INK
        except (TypeError, ValueError):
            pass
    # white text left on a background that is now light
    bg_now = kw.get("bg", kw.get("background", BG if bg_given is None else bg_given))
    for k in ("fg", "foreground"):
        if k in kw and kw[k] == "#FFFFFF" and is_light(bg_now):
            kw[k] = INK
    # boxy reliefs become a fine border, as on Studio cards
    relief = kw.get("relief")
    if relief in ("solid", "groove", "ridge", "sunken", "raised") and cls_name in ("Frame", "LabelFrame", "Label", "Canvas"):
        bd = kw.pop("bd", kw.pop("borderwidth", 1))
        kw["relief"] = "flat"
        try:
            thick = 1 if int(bd) else 0
        except (TypeError, ValueError):
            thick = 1
        kw.setdefault("highlightthickness", thick)
        kw.setdefault("highlightbackground", LINE)
        kw.setdefault("highlightcolor", LINE)
    if cls_name in ("Entry", "Spinbox", "Text", "Listbox"):
        if "bg" in kw or "background" in kw:
            k = "bg" if "bg" in kw else "background"
            if not is_light(kw[k]):
                kw[k] = SURFACE
            if kw.get("fg", kw.get("foreground")) == "#FFFFFF":
                kw["fg"] = INK
                kw.pop("foreground", None)
        kw["relief"] = "flat"
        kw.pop("bd", None)
        kw.pop("borderwidth", None)
        kw.setdefault("highlightthickness", 1)
        kw["highlightbackground"] = LINE
        kw["highlightcolor"] = BRAND
        kw.setdefault("insertbackground", INK)
    return kw


def _themed(base):
    name = base.__name__

    class Themed(base):
        def __init__(self, master=None, cnf=None, **kw):
            if cnf:
                kw = {**cnf, **kw}
            super().__init__(master, **_remap(kw, name))

        def configure(self, cnf=None, **kw):
            if isinstance(cnf, dict):
                kw = {**cnf, **kw}
                cnf = None
            if cnf is not None or not kw:
                return super().configure(cnf, **kw)
            return super().configure(**_remap(kw, name))

        config = configure

        def __setitem__(self, key, value):
            self.configure(**{key: value})

    Themed.__name__ = name
    Themed.__qualname__ = name
    return Themed


# ═══════════════════════════════ flat button ═══════════════════════════════
_DANGER = re.compile(r"\b(clear|delete|remove|reset|discard)\b", re.I)
def _kinds():
    return {
        "primary": dict(bg=BRAND, fg="#FFFFFF", hover=BRAND_DARK, border=BRAND),
        "secondary": dict(bg=RAISED, fg=INK, hover=LINE, border=LINE),
        "danger": dict(bg=SURFACE, fg=BAD, hover=BAD_TINT, border=DANGER_LINE),
        "nav": dict(bg=BG, fg=MUTE, hover=RAISED, border=BG),
    }


KINDS = _kinds()


def button_kind(bg, text):
    if isinstance(text, str) and _DANGER.search(text):
        return "danger"
    if isinstance(text, str) and text.lstrip().startswith(("⊞", "+", "−", "–", "-")) and len(text) < 24:
        return "secondary"          # method chips and +/- steppers stay neutral, as Studio's chips do
    c = _rgb(bg) if bg else None
    if c is not None and max(c) - min(c) > 0.25 and _hue_family(*c) in ("blue", "purple", "teal", "green"):
        return "primary"
    return "secondary"


class FlatButton(tk.Label):
    """Drop-in for tk.Button drawn as a Label, so colours, hover and borders look the same on every platform."""

    _IGNORED = {"relief", "bd", "borderwidth", "overrelief", "default", "repeatdelay", "repeatinterval",
                "activebackground", "activeforeground", "highlightthickness", "highlightbackground", "highlightcolor",
                "disabledforeground", "takefocus", "kind"}

    def __init__(self, master=None, cnf=None, **kw):
        if cnf:
            kw = {**cnf, **kw}
        self._command = kw.pop("command", None)
        self._state = str(kw.pop("state", "normal"))
        self._kind = kw.get("kind") or button_kind(kw.get("bg", kw.get("background")), kw.get("text"))
        self._hover = False
        kw = {k: v for k, v in kw.items() if k not in self._IGNORED and k not in ("bg", "background", "fg", "foreground")}
        if "text" in kw:
            kw["text"] = clean_text(kw["text"])
        kw["font"] = map_font(kw.get("font", font(10, "bold")))
        kw.setdefault("padx", 12)
        kw.setdefault("pady", 6)
        kw.setdefault("cursor", "hand2")
        super().__init__(master, relief="flat", bd=0, highlightthickness=1, **kw)
        self._paint()
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)

    def _paint(self):
        k = KINDS[self._kind]
        if self._state == "disabled":
            tk.Label.configure(self, bg=RAISED, fg=DISABLED, highlightbackground=LINE, highlightcolor=LINE, cursor="arrow")
        else:
            bg = k["hover"] if self._hover else k["bg"]
            tk.Label.configure(self, bg=bg, fg=k["fg"], highlightbackground=k["border"], highlightcolor=k["border"],
                               cursor="hand2")

    def _set_hover(self, on):
        self._hover = on
        self._paint()

    def _click(self, event):
        if self._state == "disabled" or self._command is None:
            return
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self._command()

    def invoke(self):
        if self._state != "disabled" and self._command is not None:
            return self._command()

    def flash(self):
        pass

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = {**cnf, **kw}
            cnf = None
        if cnf is not None or not kw:
            return tk.Label.configure(self, cnf, **kw)
        repaint = False
        if "command" in kw:
            self._command = kw.pop("command")
        if "state" in kw:
            self._state = str(kw.pop("state"))
            repaint = True
        if "kind" in kw:
            self._kind = kw.pop("kind")
            repaint = True
        for key in ("bg", "background"):
            if key in kw:
                self._kind = button_kind(kw.pop(key), self.cget("text"))
                repaint = True
        kw.pop("fg", None)
        kw.pop("foreground", None)
        kw = {k: v for k, v in kw.items() if k not in self._IGNORED}
        if "text" in kw:
            kw["text"] = clean_text(kw["text"])
        if "font" in kw:
            kw["font"] = map_font(kw["font"])
        if kw:
            tk.Label.configure(self, **kw)
        if repaint:
            self._paint()

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        if key == "command":
            return self._command
        return tk.Label.cget(self, key)

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def __getitem__(self, key):
        return self.cget(key)


# ═══════════════════════════════ ttk ═══════════════════════════════
_orig_configure = ttk.Style.configure
_orig_map = ttk.Style.map


def _style_kw(style_name, kw):
    is_button = style_name.endswith("TButton")
    out = {}
    for k, v in kw.items():
        if k == "font":
            out[k] = map_font(v)
        elif is_button and k == "background":
            kind = KINDS[button_kind(v, "")]
            out["background"] = kind["bg"]
            out.setdefault("foreground", kind["fg"])
            out["bordercolor"] = kind["border"]
            out["lightcolor"] = out["darkcolor"] = kind["bg"]
        elif is_button and k == "foreground":
            out.setdefault(k, tone(v, "fg"))
        elif k in ("background", "fieldbackground", "troughcolor", "selectbackground", "lightcolor", "darkcolor"):
            out[k] = tone(v, "bg")
        elif k in ("foreground", "selectforeground", "arrowcolor", "insertcolor", "indicatorforeground"):
            out[k] = tone(v, "fg")
        elif k == "bordercolor":
            out[k] = tone(v, "border")
        elif k == "relief" and v in ("groove", "ridge", "raised", "sunken"):
            out[k] = "flat"
        else:
            out[k] = v
    if is_button:
        out.pop("relief", None)
    return out


def _patched_configure(self, style, query_opt=None, **kw):
    if query_opt is not None or not kw:
        return _orig_configure(self, style, query_opt, **kw)
    return _orig_configure(self, style, **_style_kw(style, kw))


def _patched_map(self, style, query_opt=None, **kw):
    if query_opt is not None or not kw:
        return _orig_map(self, style, query_opt, **kw)
    is_button = style.endswith("TButton")
    out = {}
    for k, specs in kw.items():
        if k in ("background", "foreground", "fieldbackground", "bordercolor", "lightcolor", "darkcolor"):
            if is_button and k == "background":
                base = _orig_configure(self, style, "background") or SURFACE
                kind = next((n for n, d in KINDS.items() if d["bg"] == base), "secondary")
                out[k] = [("pressed", KINDS[kind]["hover"]), ("active", KINDS[kind]["hover"]), ("disabled", RAISED)]
                continue
            if is_button and k == "foreground":
                continue
            role = "fg" if k == "foreground" else "border" if k == "bordercolor" else "bg"
            out[k] = [tuple(s[:-1]) + (tone(s[-1], role),) for s in specs]
        else:
            out[k] = specs
    return _orig_map(self, style, **out) if out else None


def base_styles(style):
    """Authoritative ttk look; called after the legacy style code so these win."""
    c, m = (lambda s, **k: _orig_configure(style, s, **k)), (lambda s, **k: _orig_map(style, s, **k))
    c(".", background=BG, foreground=INK, font=font(10), bordercolor=LINE, lightcolor=SURFACE, darkcolor=SURFACE,
      troughcolor=RAISED, focuscolor=BRAND_LINE, selectbackground=BRAND_TINT, selectforeground=INK,
      fieldbackground=SURFACE, insertcolor=INK)
    m(".", foreground=[("disabled", DISABLED)])
    c("TFrame", background=BG)
    c("TLabel", background=BG, foreground=INK)
    for name, kind in (("TButton", "secondary"), ("Accent.TButton", "primary"), ("Danger.TButton", "danger")):
        k = KINDS[kind]
        c(name, background=k["bg"], foreground=k["fg"], bordercolor=k["border"], lightcolor=k["bg"], darkcolor=k["bg"],
          relief="flat", padding=(12, 6), font=font(10, "bold" if kind == "primary" else "normal"), focusthickness=0)
        m(name, background=[("disabled", RAISED), ("pressed", k["hover"]), ("active", k["hover"])],
          foreground=[("disabled", DISABLED)], bordercolor=[("focus", BRAND_LINE)],
          lightcolor=[("pressed", k["hover"]), ("active", k["hover"])], darkcolor=[("pressed", k["hover"]), ("active", k["hover"])])
    for legacy, kind in (("Custom.TButton", "primary"), ("Blue.TButton", "primary"), ("Green.TButton", "primary"),
                         ("Purple.TButton", "primary"), ("Red.TButton", "danger"), ("Orange.TButton", "secondary"),
                         ("Small.TButton", "secondary")):
        k = KINDS[kind]
        c(legacy, background=k["bg"], foreground=k["fg"], bordercolor=k["border"], lightcolor=k["bg"], darkcolor=k["bg"],
          relief="flat", font=font(9 if legacy == "Small.TButton" else 10, "bold"),
          padding=(6, 2) if legacy == "Small.TButton" else (12, 6))
        m(legacy, background=[("disabled", RAISED), ("pressed", k["hover"]), ("active", k["hover"])],
          foreground=[("disabled", DISABLED), ("active", k["fg"])])
    for name in ("TEntry", "TSpinbox", "TCombobox"):
        c(name, fieldbackground=SURFACE, background=SURFACE, foreground=INK, bordercolor=LINE, lightcolor=SURFACE,
          darkcolor=SURFACE, arrowcolor=MUTE, padding=(6, 4), insertcolor=INK)
        m(name, bordercolor=[("focus", BRAND)], lightcolor=[("focus", BRAND_TINT)],
          fieldbackground=[("readonly", SURFACE), ("disabled", RAISED)], foreground=[("disabled", DISABLED)])
    for name in ("TNotebook", "Data.TNotebook"):
        c(name, background=BG, borderwidth=0, tabmargins=(0, 4, 0, 0), bordercolor=LINE, lightcolor=BG, darkcolor=BG)
        c(name + ".Tab", background=BG, foreground=MUTE, padding=(9, 5), font=font(10), bordercolor=LINE,
          lightcolor=BG, darkcolor=BG, focuscolor=BG)
        m(name + ".Tab", background=[("selected", SURFACE), ("active", RAISED)],
          foreground=[("selected", BRAND_TEXT), ("active", INK)], lightcolor=[("selected", SURFACE)],
          font=[("selected", font(10, "bold"))])
    c("Shell.TNotebook", background=BG, borderwidth=0, tabmargins=0, bordercolor=BG, lightcolor=BG, darkcolor=BG)
    style.layout("Shell.TNotebook.Tab", [])
    c("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=INK, rowheight=28, bordercolor=LINE,
      font=font(10))
    m("Treeview", background=[("selected", BRAND_TINT)], foreground=[("selected", INK)])
    c("Treeview.Heading", background=RAISED, foreground=MUTE, font=font(9, "bold"), relief="flat", bordercolor=LINE,
      lightcolor=RAISED, darkcolor=RAISED, padding=(6, 5))
    m("Treeview.Heading", background=[("active", LINE)])
    for o in ("Vertical", "Horizontal"):
        c(f"{o}.TScrollbar", background=RAISED, troughcolor=BG, bordercolor=BG, lightcolor=RAISED, darkcolor=RAISED,
          arrowcolor=MUTE, gripcount=0, arrowsize=12, relief="flat")
        m(f"{o}.TScrollbar", background=[("active", LINE)])
    c("TLabelframe", background=BG, bordercolor=LINE, lightcolor=BG, darkcolor=BG, relief="solid", borderwidth=1)
    c("TLabelframe.Label", background=BG, foreground=INK, font=font(10, "bold"))
    for name in ("TCheckbutton", "TRadiobutton"):
        c(name, background=BG, foreground=INK, indicatorbackground=SURFACE, indicatorforeground=BRAND, focuscolor=BG,
          font=font(10))
        m(name, indicatorbackground=[("selected", BRAND), ("pressed", BRAND_TINT)],
          indicatorforeground=[("selected", "#FFFFFF")], background=[("active", BG)])
    c("Horizontal.TProgressbar", background=BRAND, troughcolor=RAISED, bordercolor=RAISED, lightcolor=BRAND, darkcolor=BRAND)
    c("TPanedwindow", background=BG)
    c("Sash", sashthickness=6, gripcount=0, background=LINE)
    c("TSeparator", background=LINE)
    # Studio shell pieces
    c("Card.TFrame", background=SURFACE)
    c("H1.TLabel", background=BG, foreground=INK, font=font(20, "bold"))
    c("Sub.TLabel", background=BG, foreground=MUTE, font=font(10))
    c("Eyebrow.TLabel", background=BG, foreground=MUTE, font=font(8, "bold"))


def matplotlib_style():
    """Plots use the light palette in both modes, like printed charts: tab code draws labels in black."""
    import matplotlib as mpl
    SURFACE, INK, MUTE, LINE = LIGHT["SURFACE"], LIGHT["INK"], LIGHT["MUTE"], LIGHT["LINE"]
    mpl.rcParams.update({
        "axes.prop_cycle": mpl.cycler(color=SERIES),
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": "#C9CEDB", "axes.linewidth": 0.8, "axes.labelcolor": MUTE, "axes.titlecolor": INK,
        "axes.titleweight": "bold", "axes.titlesize": 11, "axes.labelsize": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": MUTE, "ytick.color": MUTE, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "grid.color": "#E7EAF2", "grid.linewidth": 0.8, "grid.linestyle": "-",
        "legend.frameon": True, "legend.framealpha": 0.9, "legend.edgecolor": LINE, "legend.fontsize": 9,
        "lines.linewidth": 1.4, "font.size": 10,
    })


def style_toolbar(toolbar):
    """Matplotlib's navigation toolbar on a white strip (tab code may have set a dark bar after creating it)."""
    try:
        tk.Frame.configure(toolbar, bg=SURFACE, highlightthickness=0, bd=0)
        for w in toolbar.winfo_children():
            if type(w).__name__ == "_IconButton":
                continue
            if isinstance(w, tk.Frame):
                w.configure(bg=LINE)
            else:
                try:
                    w.configure(bg=SURFACE, fg=MUTE)
                except tk.TclError:
                    pass
    except tk.TclError:
        pass


def polish(widget):
    """Pass over a built widget tree: toolbars and any widget created by code the theme does not reach."""
    from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
    stack = [widget]
    while stack:
        w = stack.pop()
        if isinstance(w, NavigationToolbar2Tk):
            style_toolbar(w)
            continue
        stack.extend(w.winfo_children())


# ═══════════════════════════════ install ═══════════════════════════════
_THEMED = ("Frame", "Label", "LabelFrame", "Entry", "Text", "Canvas", "Radiobutton", "Checkbutton", "Listbox",
           "Spinbox", "Scale", "Message", "Toplevel", "PanedWindow")


def _themed_ttk_widget(base):
    class Themed(base):
        def __init__(self, master=None, **kw):
            if "text" in kw:
                kw["text"] = clean_text(kw["text"])
            if "font" in kw:
                kw["font"] = map_font(kw["font"])
            super().__init__(master, **kw)

        def configure(self, cnf=None, **kw):
            if "text" in kw:
                kw["text"] = clean_text(kw["text"])
            if "font" in kw:
                kw["font"] = map_font(kw["font"])
            return super().configure(cnf, **kw)

        config = configure

    Themed.__name__ = base.__name__
    return Themed


class _Notebook(ttk.Notebook):
    def add(self, child, **kw):
        if "text" in kw:
            kw["text"] = clean_text(kw["text"])
        return super().add(child, **kw)

    def insert(self, pos, child, **kw):
        if "text" in kw:
            kw["text"] = clean_text(kw["text"])
        return super().insert(pos, child, **kw)

    def tab(self, tab_id, option=None, **kw):
        if "text" in kw:
            kw["text"] = clean_text(kw["text"])
        return super().tab(tab_id, option, **kw)


def themed_ttk():
    mod = types.ModuleType("ttk_themed")
    mod.__dict__.update({k: v for k, v in vars(ttk).items() if not k.startswith("__")})
    for name in ("Button", "Label", "Checkbutton", "Radiobutton", "Labelframe", "Menubutton"):
        setattr(mod, name, _themed_ttk_widget(getattr(ttk, name)))
    mod.LabelFrame = mod.Labelframe
    mod.Notebook = _Notebook
    return mod


def themed_tk():
    mod = types.ModuleType("tkinter_themed")
    mod.__dict__.update({k: v for k, v in vars(tk).items() if not k.startswith("__")})
    for name in _THEMED:
        setattr(mod, name, _themed(getattr(tk, name)))
    mod.Button = FlatButton
    return mod


def install(root, modules=()):
    """Theme the app: fonts, option database, ttk patching, matplotlib, and a themed `tk` for the given modules."""
    global _root, UI_FAMILY, MONO_FAMILY
    _root = root
    fams = {f.lower() for f in tkfont.families(root)}
    if sys.platform == "win32":
        UI_FAMILY, MONO_FAMILY = "Segoe UI", "Consolas"
    elif sys.platform == "darwin":
        UI_FAMILY = "Helvetica Neue"      # the system font clips the first glyph of wrapped labels in Tk 8.6
        MONO_FAMILY = "Menlo"
    else:
        UI_FAMILY = next((f for f in ("Inter", "Noto Sans", "DejaVu Sans") if f.lower() in fams), "TkDefaultFont")
        MONO_FAMILY = "DejaVu Sans Mono"
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(name).configure(family=UI_FAMILY)
        except tk.TclError:
            pass
    root.configure(bg=BG)
    for pat, val in (("*Background", BG), ("*Foreground", INK), ("*Font", font(10)), ("*highlightThickness", 0),
                     ("*activeBackground", RAISED), ("*selectBackground", BRAND_TINT), ("*selectForeground", INK),
                     ("*Entry.Background", SURFACE), ("*Text.Background", SURFACE), ("*Listbox.Background", SURFACE),
                     ("*Spinbox.Background", SURFACE), ("*insertBackground", INK), ("*troughColor", RAISED),
                     ("*Menu.Background", SURFACE), ("*Menu.activeBackground", BRAND_TINT),
                     ("*Menu.activeForeground", INK)):
        root.option_add(pat, val)
    ttk.Style.configure = _patched_configure
    ttk.Style.map = _patched_map
    matplotlib_style()
    mod, tmod = themed_tk(), themed_ttk()
    for m in modules:
        if getattr(m, "tk", None) is tk:
            m.tk = mod
        if getattr(m, "ttk", None) is ttk:
            m.ttk = tmod
    install_toolbar(modules)
    return mod


# ═══════════════════════════════ plot toolbar ═══════════════════════════════
def _toolbar_class():
    """Matplotlib's Tk toolbar with flat, muted icons on a white strip (Studio's icon buttons)."""
    import os
    from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

    class _IconButton(tk.Label):
        def __init__(self, master, image, command, toggle, tip):
            super().__init__(master, image=image, bg=SURFACE, padx=5, pady=4, cursor="hand2", bd=0,
                             highlightthickness=1, highlightbackground=SURFACE)
            self._img, self._command, self._toggle, self._on, self._state, self._hover = image, command, toggle, False, "normal", False
            self.bind("<Enter>", lambda e: self._set(hover=True))
            self.bind("<Leave>", lambda e: self._set(hover=False))
            self.bind("<ButtonRelease-1>", self._click)

        def _set(self, hover=None):
            if hover is not None:
                self._hover = hover
            if self._on:
                bg, line = BRAND_TINT, BRAND_LINE
            elif self._hover and self._state != "disabled":
                bg, line = RAISED, LINE
            else:
                bg, line = SURFACE, SURFACE
            tk.Label.configure(self, bg=bg, highlightbackground=line)

        def _click(self, e):
            if self._state != "disabled" and self._command:
                self._command()

        def select(self):
            self._on = True
            self._set()

        def deselect(self):
            self._on = False
            self._set()

        def configure(self, cnf=None, **kw):
            if "state" in kw:
                self._state = str(kw.pop("state"))
                tk.Label.configure(self, cursor="arrow" if self._state == "disabled" else "hand2")
                self._set()
            for k in ("bg", "background", "highlightbackground"):
                kw.pop(k, None)                  # the button keeps its own theme colours
            if isinstance(cnf, dict):
                cnf = {k: v for k, v in cnf.items() if k not in ("bg", "background", "highlightbackground")} or None
            if kw or cnf:
                return tk.Label.configure(self, cnf, **kw)

        config = configure

        def __setitem__(self, key, value):
            self.configure(**{key: value})

    def icon(path, size=18):
        from PIL import Image, ImageTk
        large = path.replace(".png", "_large.png")
        im = Image.open(large if os.path.exists(large) else path).convert("RGBA").resize((size, size), Image.LANCZOS)
        r, g, b = (int(MUTE[i:i + 2], 16) for i in (1, 3, 5))
        tinted = Image.new("RGBA", im.size, (r, g, b, 255))
        tinted.putalpha(im.getchannel("A"))
        return ImageTk.PhotoImage(tinted)

    class ThemedToolbar(NavigationToolbar2Tk):
        def __init__(self, canvas, window=None, **kw):
            super().__init__(canvas, window, **kw)
            try:
                tk.Frame.configure(self, bg=SURFACE, bd=0, highlightthickness=0)
                for w in self.winfo_children():
                    if isinstance(w, tk.Label) and not isinstance(w, _IconButton):
                        w.configure(bg=SURFACE, fg=MUTE, font=font(9))
            except tk.TclError:
                pass

        def _Button(self, text, image_file, toggle, command):
            img = icon(image_file) if image_file else None
            b = _IconButton(self, img, command, toggle, text)
            if img is None:
                b.configure(text=text, font=font(9))
            b.pack(side=tk.LEFT, padx=1)
            return b

        def _Spacer(self):
            s = tk.Frame(master=self, width=1, height=18, bg=LINE)
            s.pack(side=tk.LEFT, padx=6, pady=6)
            return s

        def _rescale(self):
            pass

    return ThemedToolbar


def install_toolbar(modules):
    cls = _toolbar_class()
    for m in modules:
        if hasattr(m, "NavigationToolbar2Tk"):
            m.NavigationToolbar2Tk = cls
