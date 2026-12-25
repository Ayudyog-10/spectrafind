# ui/shell.py
# ═══════════════════════════════════════════════════════════════
# ShellMixin: METASPEQ Studio-style frame around the tabs
#   left sidebar (brand, numbered workflow steps, analysis tools, licence card),
#   page header (eyebrow, title, one-line purpose, Back / Next), and the Predict page.
# The pages stay in a ttk.Notebook whose tab strip is hidden, so tab_control.select() keeps working.
# ═══════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk

from config.license_config import APP_VERSION, OWNER, COPYRIGHT
from ui import theme as T


class ShellMixin:
    """Provides build_shell(), add_page(), show_page() and the Predict page."""

    def build_shell(self):
        self.root.configure(bg=T.BG)
        self.shell = tk.Frame(self.root, bg=T.BG)
        self.shell.pack(fill="both", expand=True)

        # ── sidebar ──
        side = tk.Frame(self.shell, bg=T.SURFACE, width=236, highlightthickness=1, highlightbackground=T.LINE)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = tk.Frame(side, bg=T.SURFACE)
        brand.pack(fill="x", padx=20, pady=(16, 8))
        bar = tk.Canvas(brand, width=44, height=4, bg=T.SURFACE, highlightthickness=0)
        bar.pack(anchor="w")
        seg = 44 / len(T.SPECTRUM)
        for i, col in enumerate(T.SPECTRUM):
            bar.create_rectangle(i * seg, 0, (i + 1) * seg + 1, 4, fill=col, width=0)
        tk.Label(brand, text="SpectraFind™", bg=T.SURFACE, fg=T.INK, font=T.font(16, "bold")).pack(anchor="w", pady=(10, 0))
        tk.Label(brand, text="Chemometrics & calibration", bg=T.SURFACE, fg=T.MUTE, font=T.font(9)).pack(anchor="w")

        self.nav = tk.Frame(side, bg=T.SURFACE)
        self.nav.pack(fill="both", expand=True, padx=12)
        self._nav_items = {}

        self.licence_card = tk.Frame(side, bg=T.RAISED, highlightthickness=1, highlightbackground=T.LINE)
        tk.Label(side, text=f"SpectraFind™ is a trademark of\n{OWNER}, Kolkata, India.\n{COPYRIGHT.replace(' All rights reserved.', '')}",
                 bg=T.SURFACE, fg=T.MUTE, font=T.font(7), justify="left", anchor="w").pack(fill="x", side="bottom", padx=16, pady=(0, 12))
        self.licence_card.pack(fill="x", side="bottom", padx=14, pady=(8, 6))
        self._licence_labels = [tk.Label(self.licence_card, bg=T.RAISED, fg=f, font=T.font(s, w), anchor="w", justify="left")
                                for f, s, w in ((T.INK, 9, "bold"), (T.MUTE, 9, "normal"), (T.MUTE, 8, "normal"))]
        for lb in self._licence_labels:
            lb.pack(fill="x", padx=10, pady=(0, 0))
        self._licence_labels[0].pack_configure(pady=(8, 0))
        self._licence_labels[-1].pack_configure(pady=(2, 8))

        # appearance: Light / Dark / System
        ap = tk.Frame(side, bg=T.SURFACE)
        ap.pack(fill="x", side="bottom", padx=14, pady=(6, 0))
        tk.Label(ap, text="APPEARANCE", bg=T.SURFACE, fg=T.MUTE, font=T.font(7, "bold")).pack(anchor="w", pady=(0, 4))
        seg = tk.Frame(ap, bg=T.RAISED, highlightthickness=1, highlightbackground=T.LINE)
        seg.pack(fill="x")
        self._theme_chips = {}
        for i, (mode, label) in enumerate((("light", "Light"), ("dark", "Dark"), ("system", "System"))):
            on = getattr(self, "theme_choice", "light") == mode
            chip = tk.Label(seg, text=label, bg=T.SURFACE if on else T.RAISED, fg=T.INK if on else T.MUTE,
                            font=T.font(9, "bold" if on else "normal"), pady=4, cursor="hand2")
            chip.grid(row=0, column=i, sticky="ew", padx=2, pady=2)
            seg.columnconfigure(i, weight=1, uniform="seg")
            chip.bind("<Button-1>", lambda e, m=mode: self.change_theme(m))
            self._theme_chips[mode] = chip

        # the navigation takes the space left after the bottom items, so they are never squeezed
        self.nav.pack_forget()
        self.nav.pack(fill="both", expand=True, padx=12)

        # ── content ──
        main = tk.Frame(self.shell, bg=T.BG)
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg=T.BG)
        head.pack(fill="x", padx=28, pady=(18, 10))
        head.columnconfigure(0, weight=1)
        self.page_eyebrow = tk.Label(head, bg=T.BG, fg=T.MUTE, font=T.font(8, "bold"))
        self.page_eyebrow.grid(row=0, column=0, sticky="w")
        self.page_title = tk.Label(head, bg=T.BG, fg=T.INK, font=T.font(20, "bold"))
        self.page_title.grid(row=1, column=0, sticky="w")
        self.page_sub = tk.Label(head, bg=T.BG, fg=T.MUTE, font=T.font(10), wraplength=900, justify="left")
        self.page_sub.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))
        steps = tk.Frame(head, bg=T.BG)
        steps.grid(row=0, column=1, rowspan=2, sticky="e")
        self.help_btn = T.FlatButton(steps, text="?  Help", kind="secondary", command=lambda: self.open_context_help())
        self.help_btn.pack(side="left", padx=(0, 8))
        self.back_btn = T.FlatButton(steps, text="← Back", kind="secondary", command=lambda: self._step(-1))
        self.back_btn.pack(side="left", padx=(0, 8))
        self.next_btn = T.FlatButton(steps, text="Next →", kind="primary", command=lambda: self._step(1))
        self.next_btn.pack(side="left")
        tk.Frame(main, bg=T.LINE, height=1).pack(fill="x", padx=28)

        self.tab_control = ttk.Notebook(main, style="Shell.TNotebook")
        self.tab_control.pack(fill="both", expand=True, padx=16, pady=(8, 12))
        self.tab_control.bind("<<NotebookTabChanged>>", lambda e: self._on_page_changed())
        self._pages = []
        self._workflow = []

    # ------------------------------------------------------------------ pages
    def add_section(self, text, before=None):
        lb = tk.Label(self.nav, text=text.upper(), bg=T.SURFACE, fg=T.MUTE, font=T.font(8, "bold"), anchor="w")
        lb.pack(fill="x", padx=10, pady=(10, 2), **({"before": before} if before is not None else {}))
        return lb

    def add_page(self, title, subtitle, step=None, nav_label=None, nav_before=None, eyebrow=None):
        """New page frame. step: workflow number (shown in the sidebar and header) or None for a tool."""
        frame = ttk.Frame(self.tab_control)
        self.tab_control.add(frame, text=title)
        info = {"title": title, "sub": subtitle, "step": step, "frame": frame, "eyebrow": eyebrow}
        self._pages.append(info)
        if step is not None:
            self._workflow.append(info)
        row = tk.Frame(self.nav, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.SURFACE, cursor="hand2")
        row.pack(fill="x", pady=1, **({"before": nav_before} if nav_before is not None else {}))
        badge = tk.Canvas(row, width=22, height=22, bg=T.SURFACE, highlightthickness=0)
        badge.pack(side="left", padx=(8, 8), pady=3)
        lbl = tk.Label(row, text=nav_label or title, bg=T.SURFACE, fg=T.MUTE, font=T.font(10), anchor="w")
        lbl.pack(side="left", fill="x", expand=True)
        info.update(row=row, badge=badge, label=lbl)
        for w in (row, badge, lbl):
            w.bind("<Button-1>", lambda e, f=frame: self.show_page(f))
            w.bind("<Enter>", lambda e, i=info: self._hover(i, True))
            w.bind("<Leave>", lambda e, i=info: self._hover(i, False))
        self._nav_items[str(frame)] = info
        self._paint_nav(info, False)
        return frame

    def change_theme(self, mode):
        """Save the appearance choice and restart SpectraFind to apply it (after asking)."""
        if mode == getattr(self, "theme_choice", "light"):
            return
        from tkinter import messagebox
        T.save_preference(mode)
        if messagebox.askyesno("Appearance", f"{mode.capitalize()} appearance is saved. Restart SpectraFind now to "
                               "apply it?\n\nUnsaved work (loaded data, models not yet saved) will be lost. Choose No "
                               "to apply it the next time SpectraFind starts."):
            import os
            import subprocess
            import sys
            args = [sys.executable] + (sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv)
            subprocess.Popen(args, cwd=os.getcwd())
            self.root.destroy()
            sys.exit(0)

    def show_page(self, frame):
        self.tab_control.select(frame)

    def _current(self):
        try:
            return self._nav_items.get(self.tab_control.select())
        except tk.TclError:
            return None

    def _hover(self, info, on):
        if info is not self._current():
            col = T.RAISED if on else T.SURFACE
            for w in (info["row"], info["badge"], info["label"]):
                w.configure(bg=col)
            info["row"].configure(highlightbackground=col)
            self._draw_badge(info, False, col)

    def _draw_badge(self, info, active, bg):
        c = info["badge"]
        c.delete("all")
        c.configure(bg=bg)
        if info["step"] is not None:
            fill, ink = (T.BRAND, "#FFFFFF") if active else (T.SURFACE, T.MUTE)
            c.create_oval(2, 2, 20, 20, fill=fill, outline=T.BRAND if active else T.LINE)
            c.create_text(11, 11, text=str(info["step"]), fill=ink, font=T.font(8, "bold"))
        else:
            c.create_oval(8, 8, 14, 14, fill=T.BRAND if active else T.DOT, outline="")

    def _paint_nav(self, info, active):
        bg = T.BRAND_TINT if active else T.SURFACE
        info["row"].configure(bg=bg, highlightbackground=T.BRAND_LINE if active else T.SURFACE)
        info["label"].configure(bg=bg, fg=T.INK if active else T.MUTE, font=T.font(10, "bold" if active else "normal"))
        self._draw_badge(info, active, bg)

    def _on_page_changed(self):
        cur = self._current()
        for info in self._pages:
            self._paint_nav(info, info is cur)
        if cur is None:
            return
        n = len(self._workflow)
        self.page_eyebrow.configure(text=f"STEP {cur['step']} OF {n}" if cur["step"] else (cur.get("eyebrow") or "ANALYSIS TOOL"))
        self.page_title.configure(text=cur["title"])
        self.page_sub.configure(text=cur["sub"])
        if cur["step"] is None:
            self.back_btn.pack_forget()
            self.next_btn.pack_forget()
            return
        i = cur["step"] - 1
        self.back_btn.pack_forget()
        self.next_btn.pack_forget()
        if i > 0:
            self.back_btn.configure(text=f"← {self._workflow[i - 1]['title']}")
            self.back_btn.pack(side="left", padx=(0, 8))
        if i < n - 1:
            self.next_btn.configure(text=f"Next: {self._workflow[i + 1]['title']} →")
            self.next_btn.pack(side="left")

    def _step(self, d):
        cur = self._current()
        if cur and cur["step"]:
            j = cur["step"] - 1 + d
            if 0 <= j < len(self._workflow):
                self.show_page(self._workflow[j]["frame"])

    def refresh_licence_card(self):
        st = getattr(self, "licence_state", None)
        if st is None:
            texts = ("Licence", "Not checked", f"SpectraFind {APP_VERSION}")
        else:
            days = st.days_left()
            kind = "Trial" if st.status == "TRIAL" else ("Academic" if st.is_academic else "Licensed")
            texts = (f"{kind} · {days} day{'s' if days != 1 else ''} left", st.email, f"SpectraFind {APP_VERSION}")
        last = self._licence_labels[-1]
        last.unbind("<Button-1>")
        last.configure(fg=T.MUTE, cursor="")
        gate = getattr(self, "licence_gate", None)
        client = getattr(gate, "client", None)
        if st is not None and client is not None and client.academic_eligible and st.days_left() <= 30:
            texts = texts[:2] + ("Free academic licence: apply \u203a",)
            last.configure(fg=T.BRAND, cursor="hand2")
            last.bind("<Button-1>", lambda e: gate._on_academic())
        for lb, t in zip(self._licence_labels, texts):
            lb.configure(text=t)

    # ------------------------------------------------------------------ Predict page
    def create_predict_tab(self):
        f = self.tab_predict
        wrap = tk.Frame(f, bg=T.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        card = tk.Frame(wrap, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
        card.pack(anchor="nw", fill="x")
        inner = tk.Frame(card, bg=T.SURFACE)
        inner.pack(fill="x", padx=24, pady=22)
        tk.Label(inner, text="Predict with a saved model", bg=T.SURFACE, fg=T.INK, font=T.font(13, "bold")).pack(anchor="w")
        tk.Label(inner, text="Choose a .sfmodel file, then the new spectra: one file, many files, a ZIP or a folder, from "
                             "any supported instrument export. Spectra on another wavelength grid are interpolated onto the "
                             "model's grid (never extrapolated). The model's own preprocessing and scaling are replayed exactly.",
                 bg=T.SURFACE, fg=T.MUTE, font=T.font(10), wraplength=760, justify="left").pack(anchor="w", pady=(4, 14))
        row = tk.Frame(inner, bg=T.SURFACE)
        row.pack(anchor="w")
        T.FlatButton(row, text="Predict from files or a ZIP…", kind="primary", font=T.font(11, "bold"), padx=18, pady=9,
                     command=self.predict_from).pack(side="left")
        T.FlatButton(row, text="Predict a folder…", kind="secondary", font=T.font(11), padx=16, pady=9,
                     command=lambda: self.predict_from(folder=True)).pack(side="left", padx=(10, 0))
        T.FlatButton(row, text="Older model file…", kind="secondary", font=T.font(11), padx=16, pady=9,
                     command=self.test_universal_model).pack(side="left", padx=(10, 0))
        fmt = tk.Frame(inner, bg=T.RAISED)
        fmt.pack(anchor="w", fill="x", pady=(16, 0))
        tk.Label(fmt, text="SUPPORTED FORMATS", bg=T.RAISED, fg=T.MUTE, font=T.font(8, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
        tk.Label(fmt, text="Tables: CSV, TSV, TXT, DAT, Excel (.xlsx/.xls), ODS, spectra in rows or columns, wavelength or "
                           "wavenumber headers detected  ·  JCAMP-DX (.jdx/.dx, compressed too)  ·  Thermo/GRAMS SPC  ·  "
                           "Bruker OPUS (.0, .1 …)  ·  Thermo OMNIC SPA  ·  ASD FieldSpec/LabSpec  ·  Ocean ProcSpec  ·  "
                           "MATLAB .mat  ·  folders and ZIP archives of any of these.\nOther vendors (FOSS, Metrohm, "
                           "Viavi, PerkinElmer, Unscrambler …): export CSV or JCAMP-DX from the instrument software.",
                 bg=T.RAISED, fg=T.INK, font=T.font(9), wraplength=740, justify="left").pack(anchor="w", padx=14, pady=(0, 10))

        grid = tk.Frame(wrap, bg=T.BG)
        grid.pack(anchor="nw", fill="x", pady=(14, 0))
        tiles = (("PREDICTIONS", "One value (or class) per spectrum, with sample IDs."),
                 ("IN-MODEL CHECK", "Hotelling T² and Q residual against the model's 95 % limits. Spectra outside are "
                                    "flagged, not silently reported."),
                 ("COMPARISON", "If the file has reference values, bias, SEP and RMSEP are calculated on spectra inside "
                                "the model."),
                 ("OUTPUT", "Excel workbook with Predictions and Report sheets."))
        for i, (eyebrow, text) in enumerate(tiles):
            t = tk.Frame(grid, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.LINE)
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            grid.columnconfigure(i, weight=1, uniform="tile")
            tk.Label(t, text=eyebrow, bg=T.SURFACE, fg=T.MUTE, font=T.font(8, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
            tk.Label(t, text=text, bg=T.SURFACE, fg=T.INK, font=T.font(10), wraplength=220, justify="left").pack(
                anchor="w", padx=16, pady=(0, 16))
        tk.Label(wrap, text="Older .pkl / .joblib models still open, after a warning: they can run code when loaded and do "
                            "not carry the preprocessing record.", bg=T.BG, fg=T.MUTE, font=T.font(9), wraplength=900,
                 justify="left").pack(anchor="w", pady=(14, 0))
