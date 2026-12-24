# ui/tabs/validation_tab.py
# ═══════════════════════════════════════════════════════════════
# ValidationTabMixin: ICH Q2(R2) validation of a saved model against a locked protocol
#   1. select the model (.sfmodel)   2. write and lock the protocol (acceptance criteria)
#   3. run the validation data       4. save the PDF report
# ═══════════════════════════════════════════════════════════════

import json
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from config.license_config import PRODUCT, APP_VERSION
from core import model_store, protocol as pt, q2r2, report
from core.predict import predict_package

BG, CARD, ACCENT, MUTED, INK = "#f4f6f9", "#ffffff", "#004b87", "#5b6b7b", "#1b2733"
FIELD_LABELS = {
    "placebo_max_abs": "Placebo/blank |prediction| ≤", "min_within_model_pct": "Spectra inside model ≥ (%)",
    "interferent_max_abs_bias": "Interferent |error| ≤ (or flagged)", "slope_min": "Slope ≥", "slope_max": "Slope ≤",
    "r2_min": "R² ≥", "coverage_tol_pct": "Range coverage tolerance (%)", "recovery_min": "Mean recovery ≥ (%)",
    "recovery_max": "Mean recovery ≤ (%)", "level_recovery_min": "Recovery per level ≥ (%)",
    "level_recovery_max": "Recovery per level ≤ (%)", "rmsep_max": "RMSEP ≤", "rsd_max": "RSD ≤ (%)",
    "ql_max": "Quantitation limit ≤", "max_abs_diff": "|Difference from nominal| ≤",
    "sensitivity_min_pct": "Positives identified ≥ (%)", "specificity_min_pct": "Negatives rejected ≥ (%)",
}


class ValidationTabMixin:
    """Mixin providing create_validation_tab() and the validation workflow."""

    def create_validation_tab(self):
        self.val_pkg = None
        self.val_model_path = None
        self.val_model_sha = None
        self.val_protocol = None
        self.val_results = None
        self.val_run = None

        outer = tk.Frame(self.tab_validation, bg=BG)
        outer.pack(fill=tk.BOTH, expand=True)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(0, weight=1)

        # ---- left: scrollable form ----
        left_wrap = tk.Frame(outer, bg=BG, width=520)
        left_wrap.grid(row=0, column=0, sticky="ns")
        canvas = tk.Canvas(left_wrap, bg=BG, highlightthickness=0, width=520)
        sb = ttk.Scrollbar(left_wrap, orient="vertical", command=canvas.yview)
        self.val_form = tk.Frame(canvas, bg=BG)
        self.val_form.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.val_form, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT, fill=tk.Y, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", lambda ev: canvas.yview_scroll(int(-ev.delta / 120) or (-1 if ev.delta > 0 else 1), "units")))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        f = self.val_form

        # step 1
        s1 = self._val_card(f, "1  Model to validate")
        ttk.Button(s1, text="Select model (.sfmodel)…", command=self.val_select_model).pack(anchor="w")
        self.val_model_label = tk.Label(s1, text="No model selected", bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left", wraplength=470)
        self.val_model_label.pack(anchor="w", pady=(6, 0))

        # step 2
        s2 = self._val_card(f, "2  Protocol and acceptance criteria")
        row = tk.Frame(s2, bg=CARD)
        row.pack(fill=tk.X)
        ttk.Button(row, text="New protocol", command=self.val_new_protocol).pack(side=tk.LEFT)
        ttk.Button(row, text="Open protocol…", command=self.val_open_protocol).pack(side=tk.LEFT, padx=6)
        ttk.Button(row, text="Save protocol…", command=self.val_save_protocol).pack(side=tk.LEFT)
        self.val_proto_frame = tk.Frame(s2, bg=CARD)
        self.val_proto_frame.pack(fill=tk.X, pady=(8, 0))
        lock_row = tk.Frame(s2, bg=CARD)
        lock_row.pack(fill=tk.X, pady=(8, 0))
        tk.Label(lock_row, text="Prepared by:", bg=CARD, fg=INK, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.val_prepared_by = tk.StringVar()
        self.val_prepared_entry = ttk.Entry(lock_row, textvariable=self.val_prepared_by, width=22)
        self.val_prepared_entry.pack(side=tk.LEFT, padx=6)
        self.val_lock_btn = ttk.Button(lock_row, text="🔒 Lock protocol", command=self.val_lock)
        self.val_lock_btn.pack(side=tk.LEFT)
        self.val_lock_label = tk.Label(s2, text="Draft: criteria can be edited. Lock before running.", bg=CARD,
                                       fg="#8a6d3b", font=("Segoe UI", 9), justify="left", wraplength=470)
        self.val_lock_label.pack(anchor="w", pady=(6, 0))

        # step 3
        s3 = self._val_card(f, "3  Validation data")
        tk.Label(s3, text="Columns: SampleID, Reference, Type (sample/blank/placebo/interferent or positive/negative),\n"
                          "Day, Analyst, Instrument, Robustness ('nominal' or condition), ExpectedClass; then the spectra.",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 8), justify="left").pack(anchor="w")
        row = tk.Frame(s3, bg=CARD)
        row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(row, text="Save data template…", command=self.val_save_template).pack(side=tk.LEFT)
        self.val_run_btn = ttk.Button(row, text="▶ Run validation…", command=self.val_run_validation, state="disabled")
        self.val_run_btn.pack(side=tk.LEFT, padx=6)
        tk.Label(s3, text="Run by:", bg=CARD, fg=INK, font=("Segoe UI", 9)).pack(anchor="w", pady=(6, 0))
        self.val_run_by = tk.StringVar()
        ttk.Entry(s3, textvariable=self.val_run_by, width=30).pack(anchor="w")

        # step 4
        s4 = self._val_card(f, "4  Report")
        row = tk.Frame(s4, bg=CARD)
        row.pack(fill=tk.X)
        self.val_pdf_btn = ttk.Button(row, text="Save report PDF…", command=self.val_save_report, state="disabled")
        self.val_pdf_btn.pack(side=tk.LEFT)
        self.val_json_btn = ttk.Button(row, text="Save results (JSON)…", command=self.val_save_json, state="disabled")
        self.val_json_btn.pack(side=tk.LEFT, padx=6)

        # ---- right: results ----
        right = tk.Frame(outer, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 10), pady=10)
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self.val_verdict = tk.Label(right, text="No validation run yet", font=("Segoe UI", 14, "bold"), bg=BG, fg=MUTED, anchor="w")
        self.val_verdict.grid(row=0, column=0, sticky="ew")
        tf = tk.Frame(right, bg=BG)
        tf.grid(row=1, column=0, sticky="nsew")
        tsb = ttk.Scrollbar(tf)
        tsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.val_text = tk.Text(tf, wrap="word", font=("Consolas", 10), bg=CARD, fg="#111", yscrollcommand=tsb.set, height=18)
        self.val_text.pack(fill=tk.BOTH, expand=True)
        tsb.config(command=self.val_text.yview)
        self.val_fig = Figure(figsize=(6, 3.2), dpi=90)
        self.val_ax = self.val_fig.add_subplot(111)
        self.val_canvas = FigureCanvasTkAgg(self.val_fig, master=right)
        self.val_canvas.get_tk_widget().grid(row=2, column=0, sticky="ew", pady=(8, 0))

        self.val_new_protocol(ask=False)

    # ---------------------------------------------------------------- form helpers
    def _val_card(self, parent, title):
        card = tk.Frame(parent, bg=CARD, bd=1, relief="solid", padx=12, pady=10)
        card.pack(fill=tk.X, padx=14, pady=8)
        tk.Label(card, text=title, font=("Segoe UI", 11, "bold"), bg=CARD, fg=ACCENT).pack(anchor="w", pady=(0, 6))
        return card

    def _val_build_form(self, p):
        for w in self.val_proto_frame.winfo_children():
            w.destroy()
        fr = self.val_proto_frame
        self.val_vars = {}
        self.val_enabled = {}
        self.val_widgets = []

        def field(label, key, value, width=34, r=None):
            tk.Label(fr, text=label, bg=CARD, fg=INK, font=("Segoe UI", 9)).grid(row=r, column=0, sticky="w", pady=1)
            v = tk.StringVar(value="" if value is None else str(value))
            e = ttk.Entry(fr, textvariable=v, width=width)
            e.grid(row=r, column=1, columnspan=2, sticky="w", pady=1)
            self.val_vars[key] = v
            self.val_widgets.append(e)

        r = 0
        tk.Label(fr, text=f"Type: {'quantitative (assay)' if p['kind'] == 'quantitative' else 'qualitative (identification)'}",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 9, "italic")).grid(row=r, column=0, columnspan=3, sticky="w"); r += 1
        for label, key in (("Title", "title"), ("Intended purpose", "purpose"), ("Analyte", "analyte"), ("Units", "units")):
            field(label, key, p.get(key), r=r); r += 1
        if p["kind"] == "quantitative":
            targets = (self.val_pkg or {}).get("manifest", {}).get("targets") or ["Reference 1"]
            tk.Label(fr, text="Target", bg=CARD, fg=INK, font=("Segoe UI", 9)).grid(row=r, column=0, sticky="w")
            self.val_target = tk.StringVar(value=targets[min(p.get("target_index", 0), len(targets) - 1)])
            cb = ttk.Combobox(fr, textvariable=self.val_target, values=targets, state="readonly", width=20)
            cb.grid(row=r, column=1, sticky="w"); self.val_widgets.append(cb); r += 1
            field("Reportable range: low", "range_low", p.get("range_low"), 12, r); r += 1
            field("Reportable range: high", "range_high", p.get("range_high"), 12, r); r += 1
            names = pt.QUANT_CRITERIA
        else:
            names = pt.QUAL_CRITERIA
        for k, fields in names.items():
            c = p["criteria"].get(k, {})
            en = tk.BooleanVar(value=bool(c.get("enabled")))
            self.val_enabled[k] = en
            cbx = tk.Checkbutton(fr, text=pt.CHARACTERISTIC_NAMES[k], variable=en, bg=CARD, font=("Segoe UI", 9, "bold"),
                                 fg=ACCENT, disabledforeground=ACCENT, anchor="w", activebackground=CARD, selectcolor=CARD)
            cbx.grid(row=r, column=0, columnspan=3, sticky="w", pady=(8, 0)); self.val_widgets.append(cbx); r += 1
            for fld in fields:
                tk.Label(fr, text="    " + FIELD_LABELS.get(fld, fld), bg=CARD, fg=INK, font=("Segoe UI", 9)).grid(row=r, column=0, sticky="w")
                v = tk.StringVar(value="" if c.get(fld) is None else str(c.get(fld)))
                e = ttk.Entry(fr, textvariable=v, width=10)
                e.grid(row=r, column=1, sticky="w"); self.val_widgets.append(e)
                self.val_vars[(k, fld)] = v
                r += 1
            if k == "accuracy":
                bv = tk.BooleanVar(value=bool(c.get("bias_not_significant", True)))
                self.val_vars[("accuracy", "bias_not_significant")] = bv
                b = tk.Checkbutton(fr, text="    Bias must not be significant (t-test, 95 %)", variable=bv, bg=CARD, fg=INK, disabledforeground=MUTED,
                                   font=("Segoe UI", 9), activebackground=CARD, selectcolor=CARD)
                b.grid(row=r, column=0, columnspan=3, sticky="w"); self.val_widgets.append(b); r += 1
        self._val_set_editable(not p.get("lock"))

    def _val_set_editable(self, editable):
        for w in self.val_widgets:
            try:
                w.configure(state="normal" if editable else "disabled")
            except tk.TclError:
                pass
        for w in self.val_widgets:
            if isinstance(w, ttk.Combobox) and editable:
                w.configure(state="readonly")
        self.val_lock_btn.configure(state="normal" if editable else "disabled")
        self.val_prepared_entry.configure(state="normal" if editable else "disabled")

    def _val_read_form(self):
        p = self.val_protocol
        num = lambda s: None if s.strip() == "" else float(s)
        q = dict(p)
        for key in ("title", "purpose", "analyte", "units"):
            q[key] = self.val_vars[key].get().strip()
        if p["kind"] == "quantitative":
            q["range_low"] = num(self.val_vars["range_low"].get())
            q["range_high"] = num(self.val_vars["range_high"].get())
            targets = (self.val_pkg or {}).get("manifest", {}).get("targets") or ["Reference 1"]
            q["target_index"] = targets.index(self.val_target.get()) if self.val_target.get() in targets else 0
        crit = {}
        for k, en in self.val_enabled.items():
            c = {"enabled": bool(en.get())}
            for (kk, fld), v in ((key, v) for key, v in self.val_vars.items() if isinstance(key, tuple)):
                if kk != k:
                    continue
                c[fld] = bool(v.get()) if fld == "bias_not_significant" else num(v.get())
            crit[k] = c
        q["criteria"] = crit
        q["model_file"] = os.path.basename(self.val_model_path) if self.val_model_path else ""
        q["model_sha256"] = self.val_model_sha or ""
        return q

    # ---------------------------------------------------------------- actions
    def val_select_model(self):
        path = filedialog.askopenfilename(filetypes=[("SpectraFind model", "*.sfmodel")], title="Select the model to validate")
        if not path:
            return
        try:
            self.val_pkg = model_store.load(path)
        except model_store.ModelFileError as e:
            messagebox.showerror("Model file refused", str(e))
            return
        self.val_model_path, self.val_model_sha = path, q2r2.sha256_file(path)
        man = self.val_pkg["manifest"]
        self.val_model_label.configure(
            fg="#111", text=f"{os.path.basename(path)}\n{man.get('model_name')} ({man.get('task')}), saved {man.get('created')}\n"
                            f"Spectral columns: {self.val_pkg['recipe']['input_columns']}   SHA-256 {self.val_model_sha[:16]}…")
        kind = "qualitative" if man.get("task") == "classification" else "quantitative"
        if self.val_protocol is None or self.val_protocol.get("lock") is None or self.val_protocol["kind"] != kind:
            self.val_new_protocol(ask=False, kind=kind)
        elif self.val_protocol["model_sha256"] != self.val_model_sha:
            messagebox.showwarning("Different model", "The locked protocol was written for a different model file. "
                                   "Open the matching protocol or start a new one.")
        self._val_update_run_state()

    def val_new_protocol(self, ask=True, kind=None):
        if ask and self.val_protocol and self.val_protocol.get("lock") is None:
            if not messagebox.askyesno("New protocol", "Discard the current draft?"):
                return
        if kind is None:
            kind = "qualitative" if (self.val_pkg or {}).get("task") == "classification" else "quantitative"
        self.val_protocol = pt.default_protocol(kind)
        self.val_results = None
        self._val_build_form(self.val_protocol)
        self.val_lock_label.configure(text="Draft: criteria can be edited. Lock before running.", fg="#8a6d3b")
        self._val_update_run_state()

    def val_open_protocol(self):
        path = filedialog.askopenfilename(filetypes=[("SpectraFind protocol", "*.sfprotocol"), ("JSON", "*.json")])
        if not path:
            return
        try:
            p = pt.load(path)
        except (pt.ProtocolError, ValueError) as e:
            messagebox.showerror("Protocol refused", str(e))
            return
        self.val_protocol = p
        self._val_build_form(p)
        self._val_show_lock()
        if p.get("lock") and self.val_model_sha and p["model_sha256"] != self.val_model_sha:
            messagebox.showwarning("Different model", f"This protocol was locked for model file {p.get('model_file')}, "
                                   "not the selected one.")
        self._val_update_run_state()

    def val_save_protocol(self):
        if self.val_protocol is None:
            return
        p = self.val_protocol if self.val_protocol.get("lock") else self._val_read_form()
        path = filedialog.asksaveasfilename(defaultextension=".sfprotocol", filetypes=[("SpectraFind protocol", "*.sfprotocol")])
        if path:
            pt.save(path, p)
            messagebox.showinfo("Saved", f"Protocol saved to {path}" + ("" if p.get("lock") else "\n\n(draft, not locked)"))

    def val_lock(self):
        if self.val_pkg is None:
            messagebox.showwarning("No model", "Select the model to validate first.")
            return
        try:
            q = self._val_read_form()
        except ValueError:
            messagebox.showerror("Error", "Criteria must be numbers.")
            return
        try:
            locked = pt.lock(q, self.val_prepared_by.get())
        except pt.ProtocolError as e:
            messagebox.showerror("Protocol not complete", str(e))
            return
        if not messagebox.askyesno("Lock protocol", "After locking, the criteria cannot be changed. Results are "
                                   "calculated only against a locked protocol.\n\nLock now?"):
            return
        self.val_protocol = locked
        self._val_set_editable(False)
        self._val_show_lock()
        self._val_update_run_state()

    def _val_show_lock(self):
        lk = self.val_protocol.get("lock")
        if lk:
            self.val_lock_label.configure(fg="#1e7e34", text=f"Locked by {lk['prepared_by']} at {lk['locked_at']}\n"
                                                              f"SHA-256 {lk['sha256'][:32]}…")
        else:
            self.val_lock_label.configure(text="Draft: criteria can be edited. Lock before running.", fg="#8a6d3b")

    def _val_update_run_state(self):
        ok = (self.val_pkg is not None and self.val_protocol is not None and pt.verify(self.val_protocol)
              and self.val_protocol["model_sha256"] == self.val_model_sha)
        self.val_run_btn.configure(state="normal" if ok else "disabled")
        done = self.val_results is not None
        self.val_pdf_btn.configure(state="normal" if done else "disabled")
        self.val_json_btn.configure(state="normal" if done else "disabled")

    def val_save_template(self):
        if self.val_pkg is None:
            messagebox.showwarning("No model", "Select the model first, so the template has the right spectral columns.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")], title="Save data template")
        if not path:
            return
        man = self.val_pkg["manifest"]
        n = self.val_pkg["recipe"]["input_columns"]
        heads = (man.get("extra") or {}).get("raw_spectral_headers") or [f"Spectrum {i + 1}" for i in range(n)]
        if man.get("task") == "classification":
            meta = pd.DataFrame({"SampleID": ["LOT-001", "LOT-002", "NEG-001"], "Type": ["positive", "positive", "negative"],
                                 "ExpectedClass": ["<class>", "<class>", ""]})
        else:
            ref = (man.get("targets") or ["Reference"])[0]
            meta = pd.DataFrame({"SampleID": ["S01", "S01", "S01", "S02", "PLACEBO-1", "BLANK-1"],
                                 ref: [100.0, 100.0, 100.0, 90.0, 0.0, 0.0],
                                 "Type": ["sample", "sample", "sample", "sample", "placebo", "blank"],
                                 "Day": ["D1", "D1", "D2", "D1", "D1", "D1"], "Analyst": ["A", "A", "B", "A", "A", "A"],
                                 "Instrument": ["NIR-1"] * 6, "Robustness": ["nominal"] * 6})
        spectra = pd.DataFrame(np.full((len(meta), len(heads)), np.nan), columns=heads)
        pd.concat([meta, spectra], axis=1).to_excel(path, index=False)
        messagebox.showinfo("Template saved", f"Template saved to {path}.\n\nReplace the example rows with your "
                            "validation measurements and paste the raw spectra into the spectral columns.")

    def val_run_validation(self):
        p = self.val_protocol
        if not pt.verify(p):
            messagebox.showerror("Protocol", "The protocol is not locked or was changed. Lock it first.")
            return
        path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx"), ("CSV files", "*.csv")], title="Select validation data")
        if not path:
            return
        try:
            df = pd.read_csv(path) if path.lower().endswith(".csv") else pd.read_excel(path)
            man = self.val_pkg["manifest"]
            data, raw = q2r2.parse_table(df, self.val_pkg["recipe"]["input_columns"], man.get("targets"), p.get("target_index", 0))
            out = predict_package(self.val_pkg, raw)
            pred = out["pred"]
            if p["kind"] == "quantitative":
                pred = np.asarray(pred, dtype=float).reshape(len(pred), -1)[:, p.get("target_index", 0)]
                if np.isnan(data["ref"][data["type"] == "sample"]).all():
                    raise q2r2.DataError("No Reference column found (use 'Reference' or the model's target name).")
            res = q2r2.evaluate(p, data, pred, out["diag"], model_rejects=hasattr(self.val_pkg["model"], "distances"))
        except (q2r2.DataError, ValueError) as e:
            messagebox.showerror("Validation data", str(e))
            return
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Error", f"Validation failed: {e}")
            return
        inside = None if out["diag"] is None else ~out["diag"]["outside"]
        self.val_results = res
        self.val_run = {"data_path": path, "data_sha256": q2r2.sha256_file(path), "data": data, "pred": pred, "inside": inside}
        colour = {"PASS": "#1e7e34", "FAIL": "#c0392b"}.get(res["overall"], "#8a6d3b")
        self.val_verdict.configure(text=f"Overall result: {res['overall']}", fg=colour)
        self.val_text.delete("1.0", tk.END)
        self.val_text.insert("1.0", f"{p['title']}\nData: {os.path.basename(path)}   SHA-256 {self.val_run['data_sha256'][:16]}…\n"
                                    f"Protocol locked {p['lock']['locked_at']} by {p['lock']['prepared_by']}\n\n"
                             + q2r2.summary_text(p, res))
        self._val_plot()
        self._val_update_run_state()

    def _val_plot(self):
        ax = self.val_ax
        ax.clear()
        run, p = self.val_run, self.val_protocol
        d = run["data"]
        if p["kind"] == "quantitative":
            colours = {"sample": "#1f77b4", "blank": "#7f7f7f", "placebo": "#2ca02c", "interferent": "#d62728"}
            for t, col in colours.items():
                m = d["type"] == t
                if m.any():
                    ax.scatter(np.nan_to_num(d["ref"][m]), run["pred"][m], s=18, c=col, label=t, alpha=0.8)
            if run["inside"] is not None and (~run["inside"]).any():
                m = ~run["inside"]
                ax.scatter(np.nan_to_num(d["ref"][m]), run["pred"][m], s=70, facecolors="none", edgecolors="red", label="outside model")
            lo, hi = float(p["range_low"]), float(p["range_high"])
            ax.plot([lo, hi], [lo, hi], "k--", lw=1)
            ax.axvspan(lo, hi, color="#004b87", alpha=0.06, label="reportable range")
            ax.set_xlabel("Reference")
            ax.set_ylabel("Predicted")
            ax.legend(fontsize=7, loc="best")
        else:
            labels, counts = np.unique(run["pred"].astype(str), return_counts=True)
            ax.bar(labels, counts, color="#004b87")
            ax.set_ylabel("Spectra")
            ax.set_title("Identification results", fontsize=9)
        self.val_fig.tight_layout()
        self.val_canvas.draw()

    def _val_rows(self):
        run = self.val_run
        d = run["data"]
        inside = run["inside"]
        return [dict(SampleID=d["ids"][i], Type=d["type"][i],
                     Reference=None if np.isnan(d["ref"][i]) else float(d["ref"][i]),
                     Predicted=float(run["pred"][i]) if self.val_protocol["kind"] == "quantitative" else str(run["pred"][i]),
                     Inside="-" if inside is None else ("yes" if inside[i] else "NO"))
                for i in range(len(d["ids"]))]

    def val_save_report(self):
        if self.val_results is None:
            return
        run_by = self.val_run_by.get().strip()
        if not run_by:
            messagebox.showwarning("Run by", "Enter your name in 'Run by' (step 3) for the report.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")], title="Save validation report")
        if not path:
            return
        report.build(path, protocol=self.val_protocol, results=self.val_results, model_manifest=self.val_pkg["manifest"],
                     model_path=os.path.basename(self.val_model_path), model_sha256=self.val_model_sha,
                     data_path=os.path.basename(self.val_run["data_path"]), data_sha256=self.val_run["data_sha256"],
                     rows=self._val_rows(), software=f"{PRODUCT} {APP_VERSION}", run_by=run_by)
        messagebox.showinfo("Report saved", f"Validation report saved to\n{path}")

    def val_save_json(self):
        if self.val_results is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")], title="Save validation results")
        if not path:
            return
        doc = {"software": f"{PRODUCT} {APP_VERSION}", "protocol": self.val_protocol, "model_file": os.path.basename(self.val_model_path),
               "model_sha256": self.val_model_sha, "data_file": os.path.basename(self.val_run["data_path"]),
               "data_sha256": self.val_run["data_sha256"], "results": model_store._jsonable(self.val_results),
               "rows": model_store._jsonable(self._val_rows())}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
        messagebox.showinfo("Saved", f"Results saved to {path}")
