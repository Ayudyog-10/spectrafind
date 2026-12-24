# Manual GUI smoke test of the full workflow. Usage: python tests/app_workflow_smoke.py <project root> <output folder>
"""Drive the real SpectraFind app: load (with sample IDs) -> wavelength cut -> MSC/SG/1st deriv -> PLS (Kennard-Stone)
-> save .sfmodel -> predict a new file with references and out-of-model spectra -> Stats; plus SIMCA, ANN, legacy file."""
import os, sys, time, subprocess, pickle
from pathlib import Path
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"; os.environ["KERAS_BACKEND"] = "tensorflow"
REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(REPO)); os.chdir(OUT)
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import tkinter as tk
from tkinter import filedialog, messagebox

log = []
# ---------- synthetic data on the app's 256-point wavelength axis ----------
wl = pd.read_excel(REPO / "wavelength_real.xlsx")["Wavelength"].values
rng = np.random.default_rng(11)
def make(conc, other, base, noise=0.002):
    x = (wl - wl.min()) / np.ptp(wl)
    return (conc[:, None] * 0.05 * np.exp(-((x - 0.35) / 0.06) ** 2) + other[:, None] * 0.04 * np.exp(-((x - 0.7) / 0.08) ** 2)
            + base[:, None] * (1 + 0.3 * x) + rng.normal(0, noise, (len(conc), len(wl))))
def frame(ids, ref, X):
    return pd.concat([pd.DataFrame({"SampleID": ids, "Reference": ref}), pd.DataFrame(X, columns=[f"{w:.2f}" for w in wl])], axis=1)
n, reps = 40, 3
conc = rng.uniform(1, 10, n); other = rng.uniform(0, 5, n); base = rng.uniform(0.4, 0.8, n)
ids = np.repeat([f"S{i:02d}" for i in range(n)], reps)
Xtr = make(np.repeat(conc, reps), np.repeat(other, reps), np.repeat(base, reps) + rng.normal(0, 0.01, n * reps))
frame(ids, np.repeat(conc, reps).round(3), Xtr).to_excel(OUT / "train.xlsx", index=False)
m = 10
c2 = rng.uniform(1.5, 9.5, m); o2 = rng.uniform(0, 5, m); b2 = rng.uniform(0.45, 0.75, m)
Xnew = make(np.repeat(c2, 2), np.repeat(o2, 2), np.repeat(b2, 2))
xo = (wl - wl.min()) / np.ptp(wl)
Xout = make(np.array([5.0, 5, 5]), np.array([2.0, 2, 2]), np.array([0.6, 0.6, 0.6])) + 0.08 * np.exp(-((xo - 0.52) / 0.03) ** 2)
pred_df = frame(list(np.repeat([f"N{i}" for i in range(m)], 2)) + ["BAD1", "BAD2", "BAD3"],
                np.r_[np.repeat(c2, 2), [5, 5, 5]].round(3), np.vstack([Xnew, Xout]))
pred_df.to_excel(OUT / "predict.xlsx", index=False)

# ---------- stub dialogs ----------
opens, saves, msgs = [], [], []
filedialog.askopenfilename = lambda **k: opens.pop(0)
filedialog.askopenfilenames = lambda **k: (opens.pop(0),)
filedialog.askdirectory = lambda **k: opens.pop(0)
filedialog.asksaveasfilename = lambda **k: saves.pop(0) if saves else ""
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, (lambda nm: lambda *a, **k: msgs.append((nm, a[0] if a else "", a[1] if len(a) > 1 else "")))(name))
answers = []
messagebox.askyesno = lambda *a, **k: (msgs.append(("askyesno", a[0], a[1] if len(a) > 1 else "")), answers.pop(0) if answers else True)[1]

import ui.app as uiapp
class Gate:
    def __init__(self, root, app): app.initialize_main_app()
uiapp.LicenceGate = Gate

def shot(win, name):
    win.update(); time.sleep(0.5); win.update()
    x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
    if sys.platform == "darwin": subprocess.run(["screencapture", "-x", "-R", f"{x},{y},{w},{h}", str(OUT / f"{name}.png")])
def errors():
    return [m for m in msgs if m[0] == "showerror"]
def report_text(app):
    w = app.last_report_window
    t = [c for c in w.winfo_children()[0].winfo_children() if isinstance(c, tk.Text)][0]
    return t.get("1.0", "end")

root = tk.Tk(); root.geometry("1300x850+40+40")
app = uiapp.CalibrationApp(root); root.update()

# 1. load with sample IDs
app.toggle_header.set("Yes"); app.sample_id_column.set(1)
app.start_reference_column.set(2); app.end_reference_column.set(2)
app.start_spcetrum_column.set(3); app.end_spectrum_column.set(258)
opens.append(str(OUT / "train.xlsx")); app.load_data()
assert not errors(), errors()
assert len(set(app.sample_ids)) == 40, app.sample_ids[:5]
log.append("load: " + msgs[-1][2].replace("\n", " "))
# 2. wavelength cut, 3. preprocessing (each step records into the recipe)
app.wavelength_ranges[0][0].set(950); app.wavelength_ranges[0][1].set(1650); app.load_data_selection()
saves += ["", "", ""]   # the preprocessing buttons offer to save the processed data
app.msc_button_clicked(); app.sg_window.set(11); app.sg_button_clicked(); app.first_derivative_button_clicked()
assert not errors(), errors()
from core import processing as pr
replay = pr.apply_recipe(app.recipe, pd.read_excel(OUT / "train.xlsx").iloc[:, 2:].to_numpy(float))
assert np.allclose(replay, app.input_data), "recipe replay differs from processed data"
log.append("recipe: " + pr.describe(app.recipe) + " | replay identical to processed training data")

# 4. PLS with Kennard-Stone, grouped CV
app.num_components_var.set(10); app.test_data_size_var.set(0.25)
app.split_method_var.set("Kennard-Stone (by sample)")
app.build_pls_model(); root.update()
assert not errors(), errors()
sp = app._splits["PLS"]
tr_ids, te_ids = set(sp["ids_train"]), set(sp["ids_test"])
assert not tr_ids & te_ids and len(te_ids) == 10, (len(te_ids), tr_ids & te_ids)
txt = report_text(app)
for must in ("RMSECV", "Independent test set", "Repeatability (pooled SD", "Bias:", "slope", "sample ID", "Not assessed here"):
    assert must in txt, must
for banned in ("Robustness Change", "Specificity Check", "Detection Limit (DL)"):
    assert banned not in txt, banned
log.append("PLS report:\n" + txt.strip())
shot(app.last_report_window, "1_pls_report")
pdf = OUT / "pls_report.pdf"; saves.append(str(pdf)); app._save_report_pdf("PLS Model Validation Report", txt)
assert pdf.exists() and pdf.stat().st_size > 1000
app.last_report_window.destroy()

# 5. save .sfmodel
model_path = OUT / "pls.sfmodel"; saves.append(str(model_path)); app.save_pls_model()
assert not errors(), errors()
log.append("save: " + msgs[-1][2].replace("\n", " | "))
from core import model_store
pkg = model_store.load(str(model_path))
assert pkg["manifest"]["validation"]["test"][0]["n"] == 30 and pkg["outlier_model"] is not None

# 6. predict new file: references found -> validation; 3 spectra with an unseen band flagged
opens += [str(model_path), str(OUT / "predict.xlsx")]; saves.append(str(OUT / "predictions.xlsx")); answers += [True]
app.test_universal_model(); root.update()
assert not errors(), errors()
out = pd.read_excel(OUT / "predictions.xlsx", sheet_name="Predictions")
flag = out["Within model"].str.startswith("NO").values
assert flag[-3:].all(), out.tail(4)
log.append(f"prediction: {flag[:-3].sum()} of 20 normal spectra flagged, {flag[-3:].sum()} of 3 unseen-band spectra flagged")
good = out.iloc[:20]
rmsep = float(np.sqrt(((good["Predicted"] - good["Reference"]) ** 2).mean()))
log.append(f"prediction RMSEP on the 20 new in-model spectra: {rmsep:.4f}")
built = pkg["manifest"]["validation"]["test"][0]["rmsep"]
log.append(f"   (test-set RMSEP when the model was built: {built:.4f})")
assert rmsep < 1.6 * built, (rmsep, built)
ptxt = report_text(app)
assert "Independent validation (this file)" in ptxt and "Outside the model" in ptxt
shot(app.last_report_window, "2_prediction_report")
log.append("prediction report:\n" + ptxt.strip())
app.last_report_window.destroy()

# 7. Stats (Word + coefficients)
saves.append(str(OUT / "stats.docx")); app.statistics()
assert not errors(), errors(); assert (OUT / "stats.docx").exists() and (OUT / "stats_coefficients.xlsx").exists()
log.append("stats: docx and coefficients written")

# 8. legacy file: user declines -> nothing opened
legacy = OUT / "old.pkl"; pickle.dump({"model": None}, open(legacy, "wb"))
opens.append(str(legacy)); answers.append(False); n_before = len(msgs)
app.test_universal_model()
assert msgs[n_before][0] == "askyesno" and "run program code" in msgs[n_before][2] and len(msgs) == n_before + 1
log.append("legacy .pkl: warning shown, declined, not opened")

# 9. ANN (Keras) save and predict, small grid
for v, val in [(app.epochs_var, "20"), (app.learning_rate_var, "0.01"), (app.dropout_var, "0.0"),
               (app.hidden_layers_var, "1"), (app.layer_sizes_var, "16")]:
    v.set(val)
app.batch_norm_var.set(False)
app.build_ann_model(); root.update()
assert not errors(), errors()
assert set(app._splits["ANN"]["ids_test"]).isdisjoint(app._splits["ANN"]["ids_train"])
ann_path = OUT / "ann.sfmodel"; saves.append(str(ann_path)); app.save_ann_model()
assert not errors(), errors()
opens += [str(ann_path), str(OUT / "predict.xlsx")]; saves.append(str(OUT / "ann_pred.xlsx")); answers += [True]
app.test_universal_model(); root.update(); assert not errors(), errors()
ao = pd.read_excel(OUT / "ann_pred.xlsx")
log.append(f"ANN: saved as {model_store.load(str(ann_path))['manifest']['estimator_format']}, "
           f"{ao['Within model'].str.startswith('NO').values[-3:].sum()} of 3 unseen-band spectra flagged")
app.last_report_window.destroy()

# 9b. remaining regression models: train on grouped splits, save, reload
for build, save, key, fname in [("build_knn_model", "save_knn_model", "KNN", "knn"), ("build_svm_model", "save_svm_model", "SVM", "svm"),
                                ("build_xgboost_model", "save_xgboost_model", "XGBoost", "xgb"), ("build_rf_model", "save_rf_model", "Random Forest", "rf"),
                                ("build_dt_model", "save_decision_tree_model", "Decision Tree", "dt"), ("build_lr_model", "save_linear_regression_model", "Linear Regression", "lr")]:
    getattr(app, build)(); root.update()
    assert not errors(), (key, errors())
    sp = app._splits[key]
    if sp.get("ids_test") is not None:
        assert set(sp["ids_test"]).isdisjoint(sp["ids_train"]), key
    path = OUT / f"{fname}.sfmodel"; saves.append(str(path)); getattr(app, save)(); root.update()
    assert not errors(), (key, errors())
    v = model_store.load(str(path))["manifest"]["validation"]
    r = (v.get("test") or v.get("cross_validation"))[0]
    log.append(f"{key}: saved; {'test RMSEP' if v.get('test') else 'grouped RMSECV'} {r['rmsep']:.3f}")

# 10. SIMCA classification (exercises the fixed plot imports) and save/predict
app.model_var.set("SIMCA"); app.n_components_classification.delete(0, "end"); app.n_components_classification.insert(0, "3")
app.reference_values = (app.original_reference_values > 5.5).astype(float) + 1   # two classes
app.train_model(); root.update()
assert not errors(), errors()
clf_path = OUT / "simca.sfmodel"; saves.append(str(clf_path)); app.save_classification_model()
assert not errors(), errors()
cm = model_store.load(str(clf_path))
log.append(f"SIMCA: test accuracy {cm['manifest']['validation']['test']['accuracy'] * 100:.1f} %, type {type(cm['model']).__module__}.{type(cm['model']).__name__}")

# 11. instrument formats: a ZIP of JCAMP-DX files plus a reference table -> Load data; then predict a folder of
#     SPC files measured on another wavelength grid with the PLS model (interpolated onto the model's grid)
import zipfile
from tests.test_readers import spc_bytes
zp = OUT / "jcamp_batch.zip"
with zipfile.ZipFile(zp, "w") as z:
    for i, (sid, x) in enumerate(zip(ids[:30], Xtr[:30])):
        body = "\n".join(f"{w:.2f} {v:.6f}" for w, v in zip(wl, x))
        z.writestr(f"scans/{sid}_r{i % reps}.jdx", f"##TITLE={sid}\n##JCAMP-DX=4.24\n##XUNITS=NANOMETERS\n"
                   f"##YUNITS=ABSORBANCE\n##NPOINTS={len(wl)}\n##XYPOINTS=(XY..XY)\n{body}\n##END=\n")
refs = pd.DataFrame({"File": [f"{sid}_r{i % reps}" for i, sid in enumerate(ids[:30])],
                     "Reference": np.repeat(conc, reps)[:30].round(3)})
refs.to_excel(OUT / "jcamp_refs.xlsx", index=False)
opens += [str(zp), str(OUT / "jcamp_refs.xlsx")]; answers.append(True)
app.import_spectra(); root.update()
assert not errors(), errors()
assert app.input_data.shape == (30, len(wl)) and np.allclose(app.reference_values[:, 0], refs["Reference"]), app.input_data.shape
assert np.allclose(app.wavelengths, wl.round(2))
log.append("import ZIP of 30 JCAMP-DX files + reference table: " + msgs[-1][2].split("\n")[1])

folder = OUT / "spc_other_grid"; folder.mkdir(exist_ok=True)
grid2 = np.linspace(880, 1720, 300)
for i in range(m):
    (folder / f"N{i}.spc").write_bytes(spc_bytes([np.interp(grid2, wl, Xnew[2 * i])], grid2[0], grid2[-1]))
opens += [str(model_path), str(folder)]; saves.append(str(OUT / "spc_pred.xlsx"))
app.predict_from(folder=True); root.update()
assert not errors(), errors()
po = pd.read_excel(OUT / "spc_pred.xlsx", sheet_name="Predictions")
rep = pd.read_excel(OUT / "spc_pred.xlsx", sheet_name="Report")["Report"].astype(str).tolist()
assert any("interpolated" in r for r in rep), rep[:8]
err = po.set_index("SampleID")["Predicted"].reindex([f"N{i}.spc" for i in range(m)]).values - c2
log.append(f"predict folder of {m} SPC files on a 300-point 880-1720 nm grid: RMSEP {np.sqrt(np.mean(err ** 2)):.4f}, "
           f"{(po['Within model'] != 'yes').sum()} flagged")
app.last_report_window.destroy()

root.destroy()
print("\n".join(log))
print("APP E2E OK")
