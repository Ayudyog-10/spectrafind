# Manual GUI smoke test of the Data editor. Usage: python tests/data_editor_smoke.py <project root> <output folder> [light|dark]
"""Drive the real app at 1440x900: load -> Data editor: type, paste, refuse text, exclude samples and variables, sample and
variable sets, sort, find, undo/redo, computed column -> plot redrawn -> PLS with a sample set as the test set and a variable set ->
save .sfmodel -> predict full-width spectra. Screenshots go to the output folder."""
import os, sys, time, subprocess
from pathlib import Path
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"; os.environ["KERAS_BACKEND"] = "tensorflow"
REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(exist_ok=True)
MODE = sys.argv[3] if len(sys.argv) > 3 else "light"
sys.path.insert(0, str(REPO)); os.chdir(OUT)
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

log = []
wl = pd.read_excel(REPO / "wavelength_real.xlsx")["Wavelength"].values
rng = np.random.default_rng(5)
def make(conc, base):
    x = (wl - wl.min()) / np.ptp(wl)
    return conc[:, None] * 0.05 * np.exp(-((x - 0.35) / 0.06) ** 2) + base[:, None] * (1 + 0.3 * x) + rng.normal(0, 0.002, (len(conc), len(wl)))
n, reps = 30, 2
conc = rng.uniform(1, 10, n); base = rng.uniform(0.4, 0.8, n)
ids = np.repeat([f"S{i:02d}" for i in range(n)], reps)
X = make(np.repeat(conc, reps), np.repeat(base, reps))
df = pd.concat([pd.DataFrame({"SampleID": ids, "Reference": np.repeat(conc, reps).round(3),
                              "Batch": np.where(np.arange(n * reps) % 3 == 0, "B", "A")}),
                pd.DataFrame(X, columns=[f"{w:.2f}" for w in wl])], axis=1)
df.to_excel(OUT / "train.xlsx", index=False)
df.iloc[:8].to_excel(OUT / "predict.xlsx", index=False)

opens, saves, msgs, answers = [], [], [], []
filedialog.askopenfilename = lambda **k: opens.pop(0)
filedialog.askopenfilenames = lambda **k: (opens.pop(0),)
filedialog.asksaveasfilename = lambda **k: saves.pop(0) if saves else ""
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, (lambda nm: lambda *a, **k: msgs.append((nm, a[0] if a else "", a[1] if len(a) > 1 else "")))(name))
messagebox.askyesno = lambda *a, **k: (msgs.append(("askyesno", a[0], a[1] if len(a) > 1 else "")), answers.pop(0) if answers else True)[1]
names = []
simpledialog.askstring = lambda *a, **k: names.pop(0)

from ui import theme
theme.load_preference = lambda: MODE
import ui.app as uiapp
class Gate:
    def __init__(self, root, app): app.initialize_main_app()
uiapp.LicenceGate = Gate

def shot(win, name):
    win.update(); time.sleep(0.6); win.update()
    x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
    if sys.platform == "darwin": subprocess.run(["screencapture", "-x", "-R", f"{x},{y},{w},{h}", str(OUT / f"{MODE}_{name}.png")])
def errors():
    return [m for m in msgs if m[0] == "showerror"]
def settle():
    for _ in range(3):
        root.update(); time.sleep(0.15)

root = tk.Tk(); root.geometry("1440x900+0+0")
app = uiapp.CalibrationApp(root); root.update()
s = app.editor_sheet

# 1. load
app.toggle_header.set("Yes"); app.sample_id_column.set(1)
app.start_reference_column.set(2); app.end_reference_column.set(2)
app.start_spcetrum_column.set(4); app.end_spectrum_column.set(259)
opens.append(str(OUT / "train.xlsx")); app.load_data(); settle()
assert not errors(), errors()
ds = app.data_editor
assert ds is not None and ds.n_rows == 60 and len(ds.spec_cols) == 256, ds
assert s.total_rows() == 60 and s.total_columns() == 259
app.data_notebook.select(app.tab_data_editor); settle()
shot(root, "1_editor_loaded")
log.append("loaded: " + ds.summary())

# 2. typed edit through the sheet's own path (validation + <<SheetModified>>)
assert app._editor_validate({"row": 0, "column": 1, "value": "abc"}) is None
assert app._editor_validate({"row": 0, "column": 1, "value": "4,5"}) == "4.5"
old = s.get_cell_data(0, 1); s.set_cell_data(0, 1, "4.5")
app._editor_sheet_modified({"cells": {"table": {(0, 1): old}}, "eventname": "edit_table"}); settle()
assert app.reference_values[0, 0] == 4.5 and app.data.iloc[0, 1] == 4.5, app.reference_values[:2]
assert app.data_status == "RAW (edited)"
# real typing: select a metadata cell, type, Return
s.select_cell(2, 2); s.see(2, 2); s.MT.focus_force(); settle()
try:
    s.MT.event_generate("<Key>", keysym="C", keycode=ord("C")); settle()
    if s.MT.text_editor.open:
        s.MT.text_editor.tktext.delete("1.0", "end"); s.MT.text_editor.tktext.insert("1.0", "C")
        s.MT.text_editor.tktext.event_generate("<Return>"); settle()
    log.append(f"real keyboard edit: Batch of row 3 is now {ds.value(2, 2)!r} (undo label {ds.undo_label()!r})")
except Exception as e:                                  # noqa: BLE001
    log.append(f"real keyboard edit not simulated: {e}")

# 3. paste a block from the clipboard (one refused cell, one clipped row)
root.clipboard_clear(); root.clipboard_append("0.11\t0.12\n0.21\tx\n")
s.select_cell(58, 3); app.editor_paste(); settle()
assert ds.value(58, 3) == 0.11 and ds.value(59, 3) == 0.21 and ds.undo_label() == "Paste", ds.undo_label()
assert app.input_data[58, 0] == 0.11
log.append("paste status: " + app._ed_status.cget("text"))
# copy out
s.select_cell(0, 0); s.add_cell_selection(1, 1); s.add_cell_selection(0, 1); s.add_cell_selection(1, 0)
app.editor_copy(); assert root.clipboard_get().split("\n")[0].startswith("S00\t4.5"), root.clipboard_get()

# 4. exclude samples and variables; plot redrawn with greyed spectra
s.deselect("all"); s.select_row(4); s.add_row_selection(5)
app.editor_exclude("rows", True); settle()
assert app.input_data.shape[0] == 58 and "S02" not in set(app.sample_ids), app.input_data.shape
s.deselect("all"); s.select_column(3)
for c in range(4, 23):
    s.add_column_selection(c)
app.editor_exclude("cols", True); settle()
assert app.input_data.shape == (58, 236), app.input_data.shape
assert app.recipe["steps"][0]["op"] == "select_columns" and len(app.recipe["steps"][0]["indices"]) == 236
time.sleep(0.3); settle()
title = app.ax_load_data.get_title(); grey = [l for l in app.ax_load_data.lines if l.get_linestyle() == "--"]
assert "edited" in title and len(grey) == 2, (title, len(grey))
log.append(f"plot: '{title}', {len(app.ax_load_data.lines)} lines, {len(grey)} greyed excluded spectra")
s.see(0, 0); shot(root, "2_editor_excluded")

# 5. sets
s.deselect("all")
test_rows = [i for i in range(60) if ds.value(ds.key_at(i), 0) in ("S10", "S11", "S12", "S13", "S14", "S15")]
s.select_row(test_rows[0])
for r in test_rows[1:-1]:                              # one replicate left out on purpose: it must follow its sample
    s.add_row_selection(r)
names.append("test"); app.editor_new_sample_set(); settle()
assert ds.sample_sets["test"] and len(ds.sample_sets["test"]) == 11
app._ask_variable_set = lambda lo, hi: ("region", 1000.0, 1500.0)
app.editor_new_variable_set(); settle()
assert len(ds.variable_sets["region"]) > 50, len(ds.variable_sets["region"])

# 6. sort and find
app._ed_sort_var.set("Reference"); app.editor_sort(False); settle()
refs = [ds.value(k, 1) for k in ds.order]
assert refs == sorted(refs, reverse=True), refs[:5]
assert ds.set_positions("sample", "test") and len(ds.set_positions("sample", "test")) == 11
app._ed_find_var.set("S07"); app.editor_find(); settle()
cur = s.get_currently_selected(); assert ds.value(ds.key_at(cur.row), 0) == "S07", cur
app.editor_find(); cur2 = s.get_currently_selected(); assert cur2.row != cur.row
shot(root, "3_editor_sorted_find")

# 7. undo / redo
assert ds.undo_label().startswith("Sort by Reference")
app.editor_undo(); settle(); assert ds.order == list(range(60))
app.editor_redo(); settle(); assert ds.order != list(range(60))

# 8. the plot sub-tab
app.data_notebook.select(app.tab_spectra_plot); settle(); shot(root, "4_plot_after_edits")
app.data_notebook.select(app.tab_data_editor)

# 9. model page: sample set as test set, then a variable set
app.show_page(app.tab_model_page); settle()
app.num_components_var.set(5); app.test_data_size_var.set(0.2)
app.split_method_var.set("Sample set: test")
app.build_pls_model(); settle()
assert not errors(), errors()
sp = app._splits["PLS"]
assert set(sp["ids_test"]) == {"S10", "S11", "S12", "S13", "S14", "S15"}, set(sp["ids_test"])
assert len(sp["ids_test"]) == 12 and not set(sp["ids_train"]) & set(sp["ids_test"])
assert "sample set" in sp["basis"], sp["basis"]
log.append(f"PLS with sample set: {len(sp['ids_train'])} calibration / {len(sp['ids_test'])} test rows; basis: {sp['basis']}")
if getattr(app, "last_report_window", None) is not None:
    app.last_report_window.destroy()
app.variable_set_var.set("region"); app._choose_variable_set(); settle()
assert app.input_data.shape[1] == len([c for c in ds.variable_sets["region"] if c not in ds.col_excluded])
app.build_pls_model(); settle(); assert not errors(), errors()
if getattr(app, "last_report_window", None) is not None:
    app.last_report_window.destroy()
shot(root, "5_model_page_sets")
model_path = OUT / "edited.sfmodel"; saves.append(str(model_path)); app.save_pls_model(); settle()
assert not errors(), errors()
from core import model_store
pkg = model_store.load(str(model_path))
assert pkg["recipe"]["input_columns"] == 256 and pkg["recipe"]["steps"][0]["op"] == "select_columns"
log.append(f"saved model selects {len(pkg['recipe']['steps'][0]['indices'])} of 256 raw variables")
opens += [str(model_path), str(OUT / "predict.xlsx")]; saves.append(str(OUT / "predictions.xlsx")); answers += [True]
app.test_universal_model(); settle()
assert not errors(), errors()
out = pd.read_excel(OUT / "predictions.xlsx", sheet_name="Predictions")
log.append(f"predicted {len(out)} full-width spectra; RMSEP {np.sqrt(((out['Predicted'] - out['Reference']) ** 2).mean()):.3f}")
if getattr(app, "last_report_window", None) is not None:
    app.last_report_window.destroy()

# 10. the variable-set dialog, captured and closed
app.show_page(app.tab_load_data); settle()
del app._ask_variable_set
def capture():
    w = app._ed_dialog; w.update(); w.geometry(f"+{root.winfo_rootx() + 500}+{root.winfo_rooty() + 300}"); shot(w, "6_variable_set_dialog"); w.destroy()
root.after(800, capture); app.editor_new_variable_set()

# 11. computed reference column through the real dialog
app.data_notebook.select(app.tab_data_editor); settle()
n_loaded = ds.n_cols
def fill_dialog():
    v = app._ed_dialog_vars
    v["name"].set("Ref adj"); v["formula"].set("[Reference] * 1.5 + 2"); app._ed_dialog.update()
    assert "Preview" in v["preview"].cget("text"), v["preview"].cget("text")
    app._ed_dialog.geometry(f"+{root.winfo_rootx() + 460}+{root.winfo_rooty() + 220}")
    shot(app._ed_dialog, "7_computed_dialog"); v["ok"]()
root.after(800, fill_dialog); app.editor_computed_column(); settle()
assert not errors(), errors()
c = n_loaded
assert ds.n_cols == n_loaded + 1 and ds.is_computed(c) and s.total_columns() == n_loaded + 1
assert s.headers()[c] == "ƒ Ref adj", s.headers()[c]
y = np.asarray(app.reference_values)
assert y.shape[1] == 2 and np.allclose(y[:, 1], y[:, 0] * 1.5 + 2), y[:3]
assert app.data.shape[1] == n_loaded + 1 and list(app.data.columns[:3]) == ["SampleID", "Reference", "Batch"]
# typing into a computed cell is refused; editing its input updates it and the app's data
assert app._editor_validate({"column": c, "value": "5"}) is None; settle()
assert "Computed cells" in app._ed_status.cget("text"), app._ed_status.cget("text")
k0 = ds.key_at(0)
app._editor_change(ds.set_cells, [(0, 1, "7")], "Edit cell"); settle()
assert ds.value(k0, c) == 12.5, ds.value(k0, c)
assert np.isclose(app.reference_values[list(app.editor_row_keys).index(k0), 1], 12.5)
app.editor_undo(); settle(); assert ds.value(k0, c) != 12.5
s.see(0, c); s.select_column(c); settle()
shot(root, "8_editor_computed")
log.append(f"computed column: {ds.columns[c]} = {ds.computed_formula(c)}; references now {y.shape[1]}")
# model only the computed value: exclude the loaded reference, build PLS
app._editor_change(ds.set_cols_excluded, [1], True); settle()
assert app.reference_values.shape[1] == 1
app.show_page(app.tab_model_page); settle()
app.split_method_var.set("Sample set: test"); app.build_pls_model(); settle()
assert not errors(), errors()
if getattr(app, "last_report_window", None) is not None:
    app.last_report_window.destroy()
log.append("PLS on the computed reference only: OK")
app.show_page(app.tab_load_data); app.data_notebook.select(app.tab_data_editor); settle()
# removing it needs a loaded reference back first; then Remove in the edit dialog; Undo restores it
app._editor_change(ds.set_cols_excluded, [1], False); settle()
s.select_column(c); settle()
root.after(600, lambda: app._ed_dialog_vars["remove"]()); app.editor_computed_column(); settle()
assert ds.n_cols == n_loaded and app.reference_values.shape[1] == 1 and s.total_columns() == n_loaded
app.editor_undo(); settle()
assert ds.n_cols == n_loaded + 1 and app.reference_values.shape[1] == 2
log.append("computed column removed and restored by Undo: OK")

print("\n".join(log))
print(f"\nDATA EDITOR SMOKE ({MODE}) PASSED")
root.destroy()
