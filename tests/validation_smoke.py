# Manual GUI smoke test of the validation tab. Usage: python tests/validation_smoke.py <project root> <output folder>
"""PLS model -> locked protocol -> validation run (replicates, days, analysts, blanks, placebo, interferent,
robustness) -> PDF; then DD-SIMCA identification model -> qualitative protocol -> positive/negative challenge."""
import os, sys, time, subprocess
from pathlib import Path
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(REPO)); os.chdir(OUT)
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import tkinter as tk
from tkinter import filedialog, messagebox

log = []
wl = pd.read_excel(REPO / "wavelength_real.xlsx")["Wavelength"].values
x = (wl - wl.min()) / np.ptp(wl)
rng = np.random.default_rng(21)
def spec(conc, other, base, extra=0.0, noise=0.0008):
    conc, other, base = map(np.atleast_1d, (conc, other, base))
    return (conc[:, None] * 0.05 * np.exp(-((x - 0.35) / 0.06) ** 2) + other[:, None] * 0.04 * np.exp(-((x - 0.7) / 0.08) ** 2)
            + base[:, None] * (1 + 0.3 * x) + extra + rng.normal(0, noise, (len(conc), len(wl))))
cols = [f"{w:.2f}" for w in wl]
def table(meta, X):
    return pd.concat([pd.DataFrame(meta), pd.DataFrame(X, columns=cols)], axis=1)

# calibration: 40 samples x 3 scans, analyte 70-130 (% label claim)
n = 40
conc = rng.uniform(70, 130, n) / 10; other = rng.uniform(0, 5, n); base = rng.uniform(0.4, 0.8, n)
ids = np.repeat([f"C{i:02d}" for i in range(n)], 3)
table({"SampleID": ids, "Reference": np.repeat(conc * 10, 3).round(2)},
      spec(np.repeat(conc, 3), np.repeat(other, 3), np.repeat(base, 3))).to_excel(OUT / "cal.xlsx", index=False)

# validation: 5 levels x 2 samples x 2 days x 2 analysts x 2 scans, + blanks, placebo, interferent, robustness
meta, X = [], []
for lv in (80, 90, 100, 110, 120):
    for s in range(2):
        c, o, b = lv / 10 + rng.normal(0, 0.05), rng.uniform(0.5, 4.5), rng.uniform(0.45, 0.75)
        for day in ("D1", "D2"):
            for an in ("A", "B"):
                shift = rng.normal(0, 0.0005)
                for r in range(2):
                    meta.append(dict(SampleID=f"V{lv}-{s}", Reference=round(c * 10, 2), Type="sample", Day=day, Analyst=an,
                                     Instrument="NIR-1", Robustness="nominal"))
                    X.append(spec(c, o, b, shift)[0])
        if lv == 100:
            for r in range(2):
                meta.append(dict(SampleID=f"V{lv}-{s}", Reference=round(c * 10, 2), Type="sample", Day="D1", Analyst="A",
                                 Instrument="NIR-1", Robustness="sample temp +5 C"))
                X.append(spec(c, o, b, 0.002 * x)[0])
for i in range(4):
    meta.append(dict(SampleID=f"BLANK-{i}", Reference=0.0, Type="blank", Day="D1", Analyst="A", Instrument="NIR-1", Robustness="nominal"))
    X.append(spec(0.0, rng.uniform(0.5, 4.5), rng.uniform(0.45, 0.75))[0])
    meta.append(dict(SampleID=f"PLACEBO-{i}", Reference=0.0, Type="placebo", Day="D1", Analyst="A", Instrument="NIR-1", Robustness="nominal"))
    X.append(spec(0.0, rng.uniform(0.5, 4.5), rng.uniform(0.45, 0.75))[0])
meta.append(dict(SampleID="INTERF-1", Reference=100.0, Type="interferent", Day="D1", Analyst="A", Instrument="NIR-1", Robustness="nominal"))
X.append(spec(10.0, 2.0, 0.6, 0.08 * np.exp(-((x - 0.52) / 0.03) ** 2))[0])
table(pd.DataFrame(meta), np.array(X)).to_excel(OUT / "validation.xlsx", index=False)

# ---------- dialogs ----------
opens, saves, msgs, answers = [], [], [], []
filedialog.askopenfilename = lambda **k: opens.pop(0)
filedialog.asksaveasfilename = lambda **k: saves.pop(0) if saves else ""
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, (lambda nm: lambda *a, **k: msgs.append((nm, a[0] if a else "", a[1] if len(a) > 1 else "")))(name))
messagebox.askyesno = lambda *a, **k: (msgs.append(("askyesno", a[0], a[1] if len(a) > 1 else "")), answers.pop(0) if answers else True)[1]
def errors(): return [m for m in msgs if m[0] == "showerror"]
def shot(win, name):
    win.update(); time.sleep(0.6); win.update()
    if sys.platform == "darwin":
        x0, y0, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
        subprocess.run(["screencapture", "-x", "-R", f"{x0},{y0},{w},{h}", str(OUT / f"{name}.png")])

import ui.app as uiapp
class Gate:
    def __init__(self, root, app): app.initialize_main_app()
uiapp.LicenceGate = Gate
root = tk.Tk(); root.geometry("1400x900+30+30")
app = uiapp.CalibrationApp(root); root.update()

# model: SNV then PLS
app.toggle_header.set("Yes"); app.sample_id_column.set(1)
app.start_reference_column.set(2); app.end_reference_column.set(2)
app.start_spcetrum_column.set(3); app.end_spectrum_column.set(258)
opens.append(str(OUT / "cal.xlsx")); app.load_data()
# raw spectra (linear additive synthetic data)
app.num_components_var.set(8); app.build_pls_model(); root.update()
app.last_report_window.destroy()
saves.append(str(OUT / "assay.sfmodel")); app.save_pls_model()
assert not errors(), errors()

# validation tab
app.tab_control.select(app.tab_validation); root.update()
assert str(app.val_run_btn["state"]) == "disabled"
opens.append(str(OUT / "assay.sfmodel")); app.val_select_model()
v = app.val_vars
for k, val in {"title": "Assay of API in tablets by NIR (PLS)", "purpose": "Release assay, 80-120 % of label claim",
               "analyte": "API", "units": "% label claim", "range_low": "80", "range_high": "120"}.items():
    v[k].set(val)
for (k, f), val in {("specificity", "placebo_max_abs"): "5", ("specificity", "interferent_max_abs_bias"): "3",
                    ("accuracy", "rmsep_max"): "2.5", ("repeatability", "rsd_max"): "2", ("intermediate_precision", "rsd_max"): "3",
                    ("limits", "ql_max"): "10", ("robustness", "max_abs_diff"): "2"}.items():
    v[(k, f)].set(val)
v[("accuracy", "recovery_min")].set("97"); v[("accuracy", "recovery_max")].set("103")
app.val_enabled["limits"].set(True); app.val_enabled["robustness"].set(True)
app.val_lock(); root.update()                       # no name yet -> refused
assert errors() and "name of the person" in errors()[-1][2]; msgs.clear()
app.val_prepared_by.set("Dr A. Analyst"); app.val_lock(); root.update()
assert not errors(), errors()
assert app.val_protocol["lock"] and str(app.val_run_btn["state"]) == "normal"
assert str(v[("accuracy", "rmsep_max")] and app.val_widgets[0]["state"]) == "disabled"
saves.append(str(OUT / "assay.sfprotocol")); app.val_save_protocol()
opens.append(str(OUT / "validation.xlsx")); app.val_run_validation(); root.update()
assert not errors(), errors()
res = app.val_results
log.append("quantitative validation:\n" + app.val_text.get("1.0", "end").strip())
assert res["characteristics"]["specificity"]["criteria"][2]["passed"], "interferent not detected"
assert res["characteristics"]["robustness"]["status"] in ("PASS", "FAIL")
assert res["intermediate_precision"] and res["repeatability"]
shot(root, "1_validation_tab")
app.val_run_by.set("Dr A. Analyst")
saves.append(str(OUT / "validation_report.pdf")); app.val_save_report()
saves.append(str(OUT / "validation_results.json")); app.val_save_json()
assert (OUT / "validation_report.pdf").stat().st_size > 5000 and not errors(), errors()
subprocess.run(["sips", "-s", "format", "png", str(OUT / "validation_report.pdf"), "--out", str(OUT / "2_report_page1.png")], capture_output=True)

# protocol file changed after locking -> refused
import json
p = json.load(open(OUT / "assay.sfprotocol")); p["criteria"]["accuracy"]["rmsep_max"] = 99
json.dump(p, open(OUT / "tampered.sfprotocol", "w"))
opens.append(str(OUT / "tampered.sfprotocol")); app.val_open_protocol()
assert errors() and "changed after it was locked" in errors()[-1][2]; msgs.clear()
log.append("tampered protocol: refused")

# ---------- identification: DD-SIMCA ----------
def material(kind, k):
    if kind == "A": return spec(rng.uniform(9, 11, k), rng.uniform(0, 1, k), rng.uniform(0.5, 0.7, k))
    if kind == "B": return spec(rng.uniform(2, 3, k), rng.uniform(3, 5, k), rng.uniform(0.5, 0.7, k))
    return spec(rng.uniform(5, 6, k), rng.uniform(1, 2, k), rng.uniform(0.5, 0.7, k), 0.05 * np.exp(-((x - 0.5) / 0.04) ** 2))
XA, XB = material("A", 60), material("B", 60)
table({"SampleID": [f"A{i}" for i in range(60)] + [f"B{i}" for i in range(60)], "Class": [1] * 60 + [2] * 60},
      np.vstack([XA, XB])).to_excel(OUT / "id_cal.xlsx", index=False)
table({"SampleID": [f"LA{i}" for i in range(15)] + [f"LB{i}" for i in range(15)] + [f"N{i}" for i in range(10)],
       "Type": ["positive"] * 30 + ["negative"] * 10, "ExpectedClass": ["1.0"] * 15 + ["2.0"] * 15 + [""] * 10},
      np.vstack([material("A", 15), material("B", 15), material("C", 10)])).to_excel(OUT / "id_val.xlsx", index=False)
app.sample_id_column.set(1); opens.append(str(OUT / "id_cal.xlsx")); app.load_data()
app.model_var.set("DD-SIMCA (identification)"); app.n_components_classification.delete(0, "end"); app.n_components_classification.insert(0, "3")
app.train_model(); root.update(); assert not errors(), errors()
saves.append(str(OUT / "identity.sfmodel")); app.save_classification_model(); assert not errors(), errors()
opens.append(str(OUT / "identity.sfmodel")); app.val_select_model(); root.update()
assert app.val_protocol["kind"] == "qualitative"
app.val_vars["title"].set("Identification of materials A and B"); app.val_vars["purpose"].set("Incoming goods identity test")
app.val_prepared_by.set("QC lead"); app.val_lock(); root.update(); assert not errors(), errors()
opens.append(str(OUT / "id_val.xlsx")); app.val_run_validation(); root.update(); assert not errors(), errors()
log.append("identification validation:\n" + app.val_text.get("1.0", "end").strip())
crit = app.val_results["characteristics"]["identification"]["criteria"]
assert crit[1]["value"] == 100.0, crit
shot(root, "3_identification")
app.val_run_by.set("QC lead"); saves.append(str(OUT / "identity_report.pdf")); app.val_save_report(); assert not errors(), errors()

root.destroy()
print("\n".join(log)); print("VALIDATION SMOKE OK")
