"""Deterministic functions the assistant can call. They use the same core code as the app's own pages
(core.processing recipes, core.validation grouped splits and statistics, core.diagnostics T²/Q, core.model_store),
and return short summaries: the language model never receives spectra."""

import os
import re
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.cross_decomposition import PLSRegression
from sklearn.model_selection import GridSearchCV, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from config.license_config import APP_VERSION, PRODUCT
from core import model_store, readers
from core import processing as pr
from core import validation as va
from core.diagnostics import OutlierModel
from core.predict import predict_package


class WorkspaceError(ValueError):
    pass


def _r(x, d=4):
    return None if x is None else float(round(float(x), d))


class Workspace:
    def __init__(self, out_dir):
        self.out_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)
        self.datasets = {}          # name -> SpectralSet
        self.roles = {}             # name -> {"references": [...], "sample_id": col or None, "excluded": {name: reason}}
        self.candidates = {}        # "M1" -> dict
        self.saved = {}             # file name -> path

    # ───────── data ─────────
    def add_dataset(self, paths, references=None, name=None):
        s = readers.read(paths, references=references)
        name = name or f"D{len(self.datasets) + 1}"
        self.datasets[name] = s
        self.roles[name] = {"references": [], "sample_id": None, "excluded": {}}
        return name, self.describe(name)

    def _ds(self, name):
        if name not in self.datasets:
            raise WorkspaceError(f"No dataset named {name}. Datasets: {', '.join(self.datasets) or 'none'}.")
        return self.datasets[name]

    def describe(self, name):
        s = self._ds(name)
        cols = []
        if s.meta is not None:
            for c in s.meta.columns:
                v = s.meta[c]
                if pd.api.types.is_numeric_dtype(v):
                    cols.append({"column": str(c), "type": "number", "missing": int(v.isna().sum()),
                                 "min": _r(v.min()), "max": _r(v.max()), "mean": _r(v.mean()),
                                 "distinct": int(v.nunique())})
                else:
                    cols.append({"column": str(c), "type": "text", "missing": int(v.isna().sum()),
                                 "distinct": int(v.nunique()), "examples": [str(x) for x in v.dropna().unique()[:4]]})
        ax = s.axis
        flat = np.ptp(s.X, axis=1) < 1e-12
        return {"dataset": name, "spectra": s.n, "points": int(s.X.shape[1]), "formats": sorted(s.formats),
                "x_axis": None if ax is None else {"from": _r(ax.min(), 2), "to": _r(ax.max(), 2), "unit": s.unit},
                "files": len(set(s.sources)), "columns": cols,
                "sample_names_from": "ID column or file names" if readers.has_real_names(s) else "row numbers",
                "quality": {"empty_values": int(np.isnan(s.X).sum()), "flat_spectra": int(flat.sum()),
                            "signal_range": [_r(np.nanmin(s.X)), _r(np.nanmax(s.X))]},
                "roles": self.roles[name], "notes": s.notes[-5:]}

    def set_roles(self, dataset, reference_columns, sample_id_column=None):
        s = self._ds(dataset)
        cols = [] if s.meta is None else [str(c) for c in s.meta.columns]
        for c in reference_columns + ([sample_id_column] if sample_id_column else []):
            if c not in cols:
                raise WorkspaceError(f"Column '{c}' is not in {dataset}. Columns: {', '.join(cols) or 'none'}.")
        for c in reference_columns:
            v = pd.to_numeric(s.meta[c], errors="coerce")
            if v.isna().any():
                raise WorkspaceError(f"Reference column '{c}' has {int(v.isna().sum())} empty or non-numeric values.")
        self.roles[dataset].update(references=list(reference_columns), sample_id=sample_id_column)
        return {"dataset": dataset, "references": reference_columns, "sample_id": sample_id_column,
                "samples": int(len(set(self._ids(dataset)))) if sample_id_column else None}

    def exclude(self, dataset, names, reason):
        s = self._ds(dataset)
        known = set(s.names)
        missing = [n for n in names if n not in known]
        if missing:
            raise WorkspaceError(f"Not found in {dataset}: {', '.join(missing[:10])}")
        for n in names:
            self.roles[dataset]["excluded"][n] = reason
        return {"dataset": dataset, "excluded_now": len(names), "excluded_total": len(self.roles[dataset]["excluded"])}

    def _ids(self, dataset):
        s, r = self.datasets[dataset], self.roles[dataset]
        if r["sample_id"]:
            return s.meta[r["sample_id"]].astype(str).str.strip().to_numpy()
        return np.asarray(s.names, dtype=object)

    def _xy(self, dataset):
        s, r = self._ds(dataset), self.roles[dataset]
        if not r["references"]:
            raise WorkspaceError(f"Set the reference column(s) of {dataset} first (set_data_roles).")
        keep = np.array([n not in r["excluded"] for n in s.names])
        y = s.meta[r["references"]].apply(pd.to_numeric).to_numpy(float)[keep]
        ids = self._ids(dataset)[keep] if r["sample_id"] else None
        return s.X[keep], y, ids, keep

    # ───────── models ─────────
    def build_pls(self, dataset, preprocessing=(), wavelength_min=None, wavelength_max=None, max_components=15,
                  split="kennard_stone", test_fraction=0.25):
        s = self._ds(dataset)
        X, y, ids, keep = self._xy(dataset)
        recipe = pr.new_recipe(X.shape[1])
        Xp = X
        if wavelength_min is not None or wavelength_max is not None:
            if s.axis is None:
                raise WorkspaceError("This dataset has no wavelength values; a wavelength range cannot be applied.")
            lo = -np.inf if wavelength_min is None else wavelength_min
            hi = np.inf if wavelength_max is None else wavelength_max
            idx = np.flatnonzero((s.axis >= lo) & (s.axis <= hi))
            if len(idx) < 10:
                raise WorkspaceError(f"Only {len(idx)} points between {lo} and {hi}.")
            Xp, st = pr.fit_step("select_columns", Xp, indices=idx.tolist())
            recipe["steps"].append(st)
        for step in preprocessing:
            op = step["op"]
            params = {k: v for k, v in step.items() if k != "op" and v is not None}
            Xp, st = pr.fit_step(op, Xp, **params)
            recipe["steps"].append(st)
        groups, basis = va.make_groups(ids, y)
        tr, te = va.split(Xp, groups, test_fraction, split)
        folds = va.group_cv(groups[tr], 5)
        kmax = int(max(1, min(max_components, Xp.shape[1], min(len(f) for f, _ in folds) - 1)))
        grid = GridSearchCV(make_pipeline(StandardScaler(), PLSRegression()),
                            {"plsregression__n_components": range(1, kmax + 1)}, cv=folds,
                            scoring="neg_root_mean_squared_error").fit(Xp[tr], y[tr])
        k = int(grid.best_params_["plsregression__n_components"])
        curve = (-grid.cv_results_["mean_test_score"]).tolist()
        scaler = StandardScaler().fit(Xp[tr])
        model = PLSRegression(n_components=k).fit(scaler.transform(Xp[tr]), y[tr])
        cvp = cross_val_predict(make_pipeline(StandardScaler(), PLSRegression(k)), Xp[tr], y[tr], cv=folds)
        id_tr = None if ids is None else ids[tr]
        id_te = None if ids is None else ids[te]
        cal = va.regression_report(y[tr], model.predict(scaler.transform(Xp[tr])), id_tr)
        cv = va.regression_report(y[tr], cvp, id_tr)
        test = va.regression_report(y[te], model.predict(scaler.transform(Xp[te])), id_te)
        om = OutlierModel.fit(scaler.transform(Xp[tr]), n_components=k)
        d = om.evaluate(scaler.transform(Xp))
        names = np.asarray(s.names, dtype=object)[keep]
        mid = f"M{len(self.candidates) + 1}"
        self.candidates[mid] = dict(dataset=dataset, model=model, scaler=scaler, recipe=recipe, outlier=om,
                                    split=dict(basis=basis, method=split, test_fraction=test_fraction),
                                    validation=dict(calibration=cal, cross_validation=cv, test=test, components=k,
                                                    grouping=basis, split_method=split, rmsecv_curve=curve),
                                    X_raw=X, y=y, references=self.roles[dataset]["references"],
                                    wavelengths=None if s.axis is None else s.axis.tolist(),
                                    headers=None if s.axis is None else [readers._fmt_axis(v) for v in s.axis])
        flagged = names[d["outside"]].tolist()
        return {"model": mid, "method": "PLS", "preprocessing": pr.describe(recipe), "components": k,
                "rmsecv_by_components": [_r(v) for v in curve],
                "split": f"{split}, {len(set(groups[tr]))} calibration / {len(set(groups[te]))} test samples "
                         f"(grouped by {basis})",
                "calibration": _brief(cal), "cross_validation": _brief(cv), "test": _brief(test),
                "outside_model_95pct": {"count": len(flagged), "spectra": flagged[:20]}}

    def compare(self):
        rows = []
        for mid, c in self.candidates.items():
            t, cv = c["validation"]["test"][0], c["validation"]["cross_validation"][0]
            rows.append({"model": mid, "preprocessing": pr.describe(c["recipe"]), "components": c["validation"]["components"],
                         "RMSECV": _r(cv["rmsep"]), "RMSEP": _r(t["rmsep"]), "R2_test": _r(t["r2"]),
                         "bias_test": _r(t["bias"]), "bias_significant": bool(t.get("bias_significant"))})
        return {"models": rows}

    def _cand(self, mid):
        if mid not in self.candidates:
            raise WorkspaceError(f"No model {mid}. Built so far: {', '.join(self.candidates) or 'none'}.")
        return self.candidates[mid]

    def save_model(self, model_id, file_name):
        c = self._cand(model_id)
        stem = re.sub(r"[^\w\- ]", "_", file_name).strip() or model_id
        path = os.path.join(self.out_dir, stem + model_store.EXTENSION)
        if os.path.exists(path):
            raise WorkspaceError(f"{os.path.basename(path)} already exists in the output folder; choose another name.")
        model_store.save(path, model=c["model"], scaler=c["scaler"], model_name="PLS", task="regression",
                         recipe=c["recipe"], outlier_model=c["outlier"], validation=c["validation"],
                         targets=c["references"], training_X=c["X_raw"], training_y=c["y"],
                         software=f"{PRODUCT} {APP_VERSION}",
                         extra={"components": c["validation"]["components"], "raw_wavelengths": c["wavelengths"],
                                "raw_spectral_headers": c["headers"], "built_by": "SpectraFind assistant"})
        self.saved[os.path.basename(path)] = path
        return {"saved": os.path.basename(path), "folder": self.out_dir}

    def model_report(self, model_id):
        from core import brand_pdf
        c = self._cand(model_id)
        v = c["validation"]
        text = "\n".join([f"{PRODUCT} {APP_VERSION}: PLS regression ({model_id}, built by the SpectraFind assistant)",
                          f"Dataset: {c['dataset']}", f"Preprocessing applied: {pr.describe(c['recipe'])}",
                          f"Components (chosen by grouped 5-fold CV): {v['components']}",
                          f"Test set selection: {v['split_method']}; samples kept together by: {v['grouping']}", "",
                          va.format_regression(v["calibration"], "Calibration", None, c["references"]), "",
                          va.format_regression(v["cross_validation"], "Cross-validation", None, c["references"]), "",
                          va.format_regression(v["test"], "Independent test set", v["grouping"], c["references"])])
        path = os.path.join(self.out_dir, f"{model_id}_report_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        brand_pdf.text_report(path, f"PLS Model Report ({model_id})", text, kind="MOD")
        return {"report": os.path.basename(path), "folder": self.out_dir}

    def predict(self, model, dataset):
        s = self._ds(dataset)
        if model in self.candidates:
            c = self.candidates[model]
            pkg = {"recipe": c["recipe"], "scaler": c["scaler"], "model": c["model"], "outlier_model": c["outlier"],
                   "task": "regression", "label_encoder": None,
                   "manifest": {"extra": {"raw_wavelengths": c["wavelengths"], "raw_spectral_headers": c["headers"]},
                                "targets": c["references"], "model_name": "PLS"}}
        elif model in self.saved:
            pkg = model_store.load(self.saved[model])
            pkg["task"] = pkg["manifest"].get("task")
        else:
            raise WorkspaceError(f"Unknown model {model}. Use a built model ID or a saved file name.")
        raw, note = readers.align_to_model(s, pkg["manifest"], pkg["recipe"]["input_columns"])
        out = predict_package(pkg, raw)
        pred = np.asarray(out["pred"], float).reshape(len(raw), -1)
        targets = pkg["manifest"].get("targets") or [f"Reference {i + 1}" for i in range(pred.shape[1])]
        df = pd.DataFrame({"Spectrum": s.names, "File": [os.path.basename(f) for f in s.sources]})
        for j, t in enumerate(targets):
            df[f"Predicted ({t})"] = pred[:, j]
        flagged = []
        if out["diag"] is not None:
            d = out["diag"]
            df["Hotelling T2"], df["Q residual"] = d["t2"], d["q"]
            df["Within model"] = np.where(d["outside"], "NO - investigate", "yes")
            flagged = np.asarray(s.names, dtype=object)[d["outside"]].tolist()
        path = os.path.join(self.out_dir, f"predictions_{dataset}_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
        df.to_excel(path, index=False)
        return {"file": os.path.basename(path), "spectra": len(df), "alignment": note,
                "predicted_range": [_r(pred.min()), _r(pred.max())], "predicted_mean": _r(pred.mean()),
                "outside_model": {"count": len(flagged), "spectra": flagged[:20]}}


def _brief(reports):
    out = []
    for r in reports:
        out.append({k: (_r(r[k]) if isinstance(r.get(k), (float, np.floating)) else r.get(k))
                    for k in ("n", "n_samples", "r2", "rmsep", "sep", "bias", "bias_significant", "slope")
                    if k in r})
    return out
