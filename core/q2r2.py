"""Evaluation of a locked validation protocol (ICH Q2(R2) characteristics, as they apply to multivariate
NIR procedures; FDA guidance on NIR analytical procedures).

Validation data file (Excel/CSV, first row = headers). Recognised columns, any order, before the spectra:
  SampleID       physical sample; replicate scans share an ID                      (required)
  Reference      reference-method value (or the model's target name)                (quantitative)
  Type           sample | blank | placebo | interferent | positive | negative      (default: sample)
  Day, Analyst, Instrument   conditions for intermediate precision                  (optional)
  Robustness     condition label; "nominal" for the normal method                   (optional)
  ExpectedClass  identity of a positive sample                                      (qualitative)
The spectra are the last N columns (N = spectral columns the model was built from).

Formulas
  Accuracy: recovery = pred/ref·100 per measurement, mean overall and per level; bias, SEP, RMSEP and the
    bias t-test as in core/validation.py. ICH Q2(R2) minimum: 9 determinations over 3 levels.
  Response: predicted-vs-reference least squares, slope and R²; coverage of the reportable range.
  Repeatability: cells = same sample under the same condition; RSD_cell = SD/mean·100; pooled
    RSD_r = sqrt( Σ(n_i−1)·RSD_i² / Σ(n_i−1) ). Minimum 6 determinations in replicate cells.
  Intermediate precision: per sample, one-way random-effects ANOVA over conditions (Day×Analyst×Instrument):
    s_r² = MS_within, s_L² = max(0, (MS_between − MS_within)/n0), n0 = (N − Σn_j²/N)/(k − 1),
    s_IP² = s_r² + s_L²; with one measurement per condition s_IP = SD across conditions.
    RSD_IP pooled over samples weighted by N − 1.
  Quantitation limit: QL = 10·σ_blank/S, DL = 3.3·σ_blank/S (σ_blank = SD of blank predictions, S = slope);
    at least 3 blank measurements.
  Robustness: for each varied condition, mean over shared samples of (mean pred under the condition −
    mean pred under nominal).
  Identification: sensitivity = positives identified as their expected class (and inside the T²/Q limits
    unless the model has its own acceptance test, as DD-SIMCA does);
    specificity = negatives rejected (not identified, or outside the model).
"""

import hashlib

import numpy as np
import pandas as pd

from core import validation as va
from core.models import NOT_IDENTIFIED
from core.protocol import CHARACTERISTIC_NAMES

KNOWN = {"sampleid": "SampleID", "sample id": "SampleID", "sample": "SampleID", "type": "Type", "day": "Day",
         "analyst": "Analyst", "instrument": "Instrument", "robustness": "Robustness",
         "expectedclass": "ExpectedClass", "expected class": "ExpectedClass", "reference": "Reference"}
TYPES = {"sample", "blank", "placebo", "interferent", "positive", "negative"}


class DataError(Exception):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_table(df, n_spectral, target_names=None, target_index=0):
    """Split a validation table into metadata and raw spectra."""
    if df.shape[1] < n_spectral + 1:
        raise DataError(f"The file needs a SampleID column and {n_spectral} spectral columns; it has {df.shape[1]} columns.")
    meta = df.iloc[:, :df.shape[1] - n_spectral]
    raw = df.iloc[:, df.shape[1] - n_spectral:]
    try:
        raw = raw.to_numpy(dtype=float)
    except ValueError:
        raise DataError("The spectral columns (the last %d) contain text." % n_spectral)
    if np.isnan(raw).any():
        raise DataError("The spectral columns contain empty cells.")
    cols = {}
    targets = [t.lower() for t in (target_names or [])]
    for c in meta.columns:
        key = str(c).strip().lower()
        if key in KNOWN:
            cols[KNOWN[key]] = c
        elif targets and key == targets[min(target_index, len(targets) - 1)]:
            cols["Reference"] = c
    if "SampleID" not in cols:
        raise DataError("No SampleID column found among: " + ", ".join(map(str, meta.columns)))
    n = len(df)
    out = {"ids": meta[cols["SampleID"]].astype(str).str.strip().values,
           "ignored": [str(c) for c in meta.columns if c not in cols.values()]}
    out["ref"] = pd.to_numeric(meta[cols["Reference"]], errors="coerce").values if "Reference" in cols else np.full(n, np.nan)
    t = meta[cols["Type"]].fillna("sample").astype(str).str.strip().str.lower().values if "Type" in cols else np.array(["sample"] * n)
    bad = sorted(set(t) - TYPES)
    if bad:
        raise DataError("Unknown Type value(s): " + ", ".join(bad) + ". Use: " + ", ".join(sorted(TYPES)))
    out["type"] = t
    factors = [f for f in ("Day", "Analyst", "Instrument") if f in cols]
    out["factors"] = factors
    out["condition"] = (meta[[cols[f] for f in factors]].astype(str).agg(" | ".join, axis=1).values
                        if factors else np.array([""] * n))
    out["robustness"] = (meta[cols["Robustness"]].fillna("").astype(str).str.strip().values
                         if "Robustness" in cols else np.array([""] * n))
    out["expected"] = (meta[cols["ExpectedClass"]].fillna("").astype(str).str.strip().values
                       if "ExpectedClass" in cols else np.array([""] * n))
    return out, raw


# ---------------------------------------------------------------- helpers

def _crit(name, value, limit, passed, note=""):
    return {"criterion": name, "value": value, "limit": limit, "passed": passed, "note": note}


def _status(criteria):
    vals = [c["passed"] for c in criteria]
    if any(v is False for v in vals):
        return "FAIL"
    if any(v is None for v in vals) or not vals:
        return "INSUFFICIENT DATA"
    return "PASS"


def _nominal(rob):
    return np.array([r == "" or r.lower() == "nominal" for r in rob])


def repeatability(ids, cond, pred):
    """Pooled relative SD over cells (sample × condition) with at least 2 measurements."""
    num = dof = det = 0.0
    sd_num = 0.0
    for key in set(zip(ids, cond)):
        m = (ids == key[0]) & (cond == key[1])
        x = pred[m]
        if len(x) < 2:
            continue
        sd = x.std(ddof=1)
        mean = x.mean()
        if mean == 0:
            continue
        num += (len(x) - 1) * (sd / mean * 100) ** 2
        sd_num += (len(x) - 1) * sd ** 2
        dof += len(x) - 1
        det += len(x)
    if dof == 0:
        return None
    return {"rsd": float(np.sqrt(num / dof)), "sd": float(np.sqrt(sd_num / dof)), "dof": int(dof), "determinations": int(det)}


def intermediate_precision(ids, cond, pred):
    """Variance components per sample over conditions, pooled as relative variances."""
    num = dof = 0.0
    rep_num = rep_dof = 0.0
    samples = 0
    for s in np.unique(ids):
        m = ids == s
        x, c = pred[m], cond[m]
        levels = np.unique(c)
        if len(levels) < 2 or len(x) < 2:
            continue
        mean = x.mean()
        if mean == 0:
            continue
        n_j = np.array([(c == L).sum() for L in levels])
        means = np.array([x[c == L].mean() for L in levels])
        N, k = len(x), len(levels)
        ss_w = sum(((x[c == L] - x[c == L].mean()) ** 2).sum() for L in levels)
        ss_b = float((n_j * (means - mean) ** 2).sum())
        if N - k > 0:
            ms_w = ss_w / (N - k)
            ms_b = ss_b / (k - 1)
            n0 = (N - (n_j ** 2).sum() / N) / (k - 1)
            s_l2 = max(0.0, (ms_b - ms_w) / n0)
            s_ip2 = ms_w + s_l2
            rep_num += (N - k) * ms_w / mean ** 2
            rep_dof += N - k
        else:
            s_ip2 = x.var(ddof=1)
        num += (N - 1) * s_ip2 / mean ** 2
        dof += N - 1
        samples += 1
    if dof == 0:
        return None
    return {"rsd": float(np.sqrt(num / dof) * 100), "dof": int(dof), "samples": samples,
            "rsd_r": float(np.sqrt(rep_num / rep_dof) * 100) if rep_dof else None}


# ---------------------------------------------------------------- evaluation

def evaluate(protocol, data, pred, diag=None, model_rejects=False):
    """Results for every enabled characteristic. `pred`: 1-D numeric (quantitative) or labels (qualitative).

    model_rejects: the identification model has its own acceptance test (DD-SIMCA). Then positives are judged
    by it alone (requiring T²/Q as well would apply two 5 % tests); negatives count as rejected by either.
    """
    crit = protocol["criteria"]
    inside = None if diag is None else ~np.asarray(diag["outside"])
    res = {"characteristics": {}, "counts": {t: int((data["type"] == t).sum()) for t in TYPES if (data["type"] == t).any()},
           "factors": data["factors"], "ignored_columns": data["ignored"]}

    if protocol["kind"] == "qualitative":
        c = crit["identification"]
        pos = data["type"] == "positive"
        neg = data["type"] == "negative"
        need_inside = inside is not None and not model_rejects
        ok_pos = (pred[pos].astype(str) == data["expected"][pos]) & (inside[pos] if need_inside else True)
        rej_neg = (pred[neg].astype(str) == NOT_IDENTIFIED) | (~inside[neg] if inside is not None else False)
        sens = float(ok_pos.mean() * 100) if pos.any() else None
        spec = float(np.mean(rej_neg) * 100) if neg.any() else None
        cl = [_crit("Sensitivity (positives identified) %", sens, f"≥ {c['sensitivity_min_pct']}",
                    None if sens is None else sens >= c["sensitivity_min_pct"], f"{int(ok_pos.sum())} of {int(pos.sum())}"),
              _crit("Specificity (negatives rejected) %", spec, f"≥ {c['specificity_min_pct']}",
                    None if spec is None else spec >= c["specificity_min_pct"],
                    f"{int(np.sum(rej_neg))} of {int(neg.sum())}")]
        if pos.any() and not data["expected"][pos].all():
            cl.append(_crit("Every positive has an ExpectedClass", None, "required", False))
        res["characteristics"]["identification"] = {"status": _status(cl), "criteria": cl}
        res["overall"] = _status(cl)
        return res

    pred = np.asarray(pred, dtype=float)
    ref = np.asarray(data["ref"], dtype=float)
    t = data["type"]
    nominal = _nominal(data["robustness"])
    samp = (t == "sample") & nominal & ~np.isnan(ref)
    lo, hi = float(protocol["range_low"]), float(protocol["range_high"])
    rep = va.regression_report(ref[samp], pred[samp], data["ids"][samp])[0] if samp.sum() >= 3 else None
    res["sample_statistics"] = rep
    res["n_samples_rows"] = int(samp.sum())

    if crit.get("specificity", {}).get("enabled"):
        c, cl = crit["specificity"], []
        if c.get("placebo_max_abs") is not None:
            m = np.isin(t, ["placebo", "blank"]) & nominal
            worst = float(np.abs(pred[m]).max()) if m.any() else None
            cl.append(_crit("Largest |prediction| of placebo/blank", worst, f"≤ {c['placebo_max_abs']}",
                            None if worst is None else worst <= c["placebo_max_abs"], f"{int(m.sum())} spectra"))
        if c.get("min_within_model_pct") is not None:
            pct = float(inside[samp].mean() * 100) if (inside is not None and samp.any()) else None
            cl.append(_crit("Validation spectra inside the model (T²/Q) %", pct, f"≥ {c['min_within_model_pct']}",
                            None if pct is None else pct >= c["min_within_model_pct"],
                            "" if inside is not None else "model has no T²/Q limits"))
        if c.get("interferent_max_abs_bias") is not None:
            m = (t == "interferent") & nominal
            if m.any():
                flagged = ~inside[m] if inside is not None else np.zeros(m.sum(), bool)
                close = np.abs(pred[m] - ref[m]) <= c["interferent_max_abs_bias"]
                okc = flagged | np.nan_to_num(close, nan=False).astype(bool)
                cl.append(_crit("Interferent spectra detected or unaffected", f"{int(okc.sum())} of {int(m.sum())}",
                                f"flagged, or |error| ≤ {c['interferent_max_abs_bias']}", bool(okc.all()),
                                f"{int(flagged.sum())} flagged outside the model"))
            else:
                cl.append(_crit("Interferent spectra detected or unaffected", None, "", None, "no interferent spectra"))
        res["characteristics"]["specificity"] = {"status": _status(cl), "criteria": cl}

    if crit.get("range", {}).get("enabled"):
        c, cl = crit["range"], []
        if rep is None or "slope" not in rep:
            cl.append(_crit("Predicted-vs-reference regression", None, "", None, "fewer than 3 sample spectra"))
        else:
            cl.append(_crit("Slope", rep["slope"], f"{c['slope_min']} – {c['slope_max']}",
                            c["slope_min"] <= rep["slope"] <= c["slope_max"],
                            f"95 % CI {rep['slope_ci'][0]:.4f} – {rep['slope_ci'][1]:.4f}"))
            cl.append(_crit("R²", rep["r2"], f"≥ {c['r2_min']}", rep["r2"] >= c["r2_min"]))
            tol = c["coverage_tol_pct"] / 100 * (hi - lo)
            cov = rep["range_min"] <= lo + tol and rep["range_max"] >= hi - tol
            cl.append(_crit("Reference values cover the reportable range", f"{rep['range_min']:.4g} – {rep['range_max']:.4g}",
                            f"{lo:g} – {hi:g} (± {c['coverage_tol_pct']} %)", bool(cov)))
        res["characteristics"]["range"] = {"status": _status(cl), "criteria": cl}

    if crit.get("accuracy", {}).get("enabled"):
        c, cl = crit["accuracy"], []
        levels = rep.get("recovery_by_level", []) if rep else []
        n_levels = len(np.unique(np.round(ref[samp], 10)))
        enough = samp.sum() >= 9 and n_levels >= 3
        cl.append(_crit("Determinations / levels (ICH minimum 9 over 3)", f"{int(samp.sum())} / {n_levels}", "≥ 9 / ≥ 3",
                        bool(enough) if samp.any() else None))
        if rep and "recovery_mean" in rep:
            cl.append(_crit("Mean recovery %", rep["recovery_mean"], f"{c['recovery_min']} – {c['recovery_max']}",
                            c["recovery_min"] <= rep["recovery_mean"] <= c["recovery_max"]))
            if levels:
                worst = max(levels, key=lambda L: abs(L[2] - 100))
                ok = all(c["level_recovery_min"] <= L[2] <= c["level_recovery_max"] for L in levels)
                cl.append(_crit("Recovery at every level %", f"{worst[2]:.2f} (worst, at {worst[0]:g})",
                                f"{c['level_recovery_min']} – {c['level_recovery_max']}", ok, f"{len(levels)} levels"))
            else:
                cl.append(_crit("Recovery at every level %", None, "", None, "more than 12 distinct levels; see mean recovery"))
        else:
            cl.append(_crit("Mean recovery %", None, "", None, "no sample spectra with non-zero reference"))
        if rep:
            cl.append(_crit("RMSEP", rep["rmsep"], f"≤ {c['rmsep_max']}", rep["rmsep"] <= c["rmsep_max"]))
            if c.get("bias_not_significant"):
                cl.append(_crit("Bias (t-test, 95 %)", rep["bias"], "not significant",
                                (not rep["bias_significant"]) if "bias_t" in rep else None,
                                f"t = {rep['bias_t']:.3f}, t crit = {rep['bias_t_crit']:.3f}" if "bias_t" in rep else ""))
        res["characteristics"]["accuracy"] = {"status": _status(cl), "criteria": cl}

    if crit.get("repeatability", {}).get("enabled"):
        c = crit["repeatability"]
        r = repeatability(data["ids"][samp], data["condition"][samp], pred[samp])
        res["repeatability"] = r
        if r is None:
            cl = [_crit("Repeatability RSD %", None, f"≤ {c['rsd_max']}", None, "no replicate measurements")]
        else:
            cl = [_crit("Determinations in replicate sets (ICH minimum 6)", r["determinations"], "≥ 6", r["determinations"] >= 6),
                  _crit("Repeatability RSD %", r["rsd"], f"≤ {c['rsd_max']}", r["rsd"] <= c["rsd_max"],
                        f"pooled SD {r['sd']:.4g}, {r['dof']} degrees of freedom")]
        res["characteristics"]["repeatability"] = {"status": _status(cl), "criteria": cl}

    if crit.get("intermediate_precision", {}).get("enabled"):
        c = crit["intermediate_precision"]
        r = intermediate_precision(data["ids"][samp], data["condition"][samp], pred[samp]) if data["factors"] else None
        res["intermediate_precision"] = r
        if r is None:
            note = "no Day/Analyst/Instrument columns" if not data["factors"] else "no sample measured under 2 or more conditions"
            cl = [_crit("Intermediate precision RSD %", None, f"≤ {c['rsd_max']}", None, note)]
        else:
            cl = [_crit("Intermediate precision RSD %", r["rsd"], f"≤ {c['rsd_max']}", r["rsd"] <= c["rsd_max"],
                        f"factors: {', '.join(data['factors'])}; {r['samples']} samples, {r['dof']} degrees of freedom")]
        res["characteristics"]["intermediate_precision"] = {"status": _status(cl), "criteria": cl}

    if crit.get("limits", {}).get("enabled"):
        c = crit["limits"]
        blanks = ((t == "blank") | ((t == "sample") & (ref == 0))) & nominal
        if blanks.sum() >= 3 and rep and rep.get("slope", 0) > 0:
            sd_b = float(pred[blanks].std(ddof=1))
            ql, dl = 10 * sd_b / rep["slope"], 3.3 * sd_b / rep["slope"]
            res["limits"] = {"dl": dl, "ql": ql, "n_blanks": int(blanks.sum())}
            cl = [_crit("Quantitation limit", ql, f"≤ {c['ql_max']}", ql <= c["ql_max"],
                        f"DL {dl:.4g}; {int(blanks.sum())} blank measurements")]
        else:
            cl = [_crit("Quantitation limit", None, f"≤ {c['ql_max']}", None, "needs at least 3 blank measurements")]
        res["characteristics"]["limits"] = {"status": _status(cl), "criteria": cl}

    if crit.get("robustness", {}).get("enabled"):
        c, cl = crit["robustness"], []
        rob = data["robustness"]
        has = rob != ""
        nom = has & _nominal(rob)
        varied = sorted(set(rob[has & ~nom]))
        res["robustness"] = []
        if not nom.any() or not varied:
            cl.append(_crit("Robustness conditions", None, "", None, "needs a 'nominal' condition and at least one varied condition"))
        for v in varied:
            diffs = []
            for s in set(data["ids"][rob == v]) & set(data["ids"][nom]):
                diffs.append(pred[(rob == v) & (data["ids"] == s)].mean() - pred[nom & (data["ids"] == s)].mean())
            d = float(np.mean(diffs)) if diffs else None
            res["robustness"].append({"condition": v, "mean_diff": d, "samples": len(diffs)})
            cl.append(_crit(f"Mean difference from nominal: {v}", d, f"|d| ≤ {c['max_abs_diff']}",
                            None if d is None else abs(d) <= c["max_abs_diff"], f"{len(diffs)} shared samples"))
        res["characteristics"]["robustness"] = {"status": _status(cl), "criteria": cl}

    statuses = [v["status"] for v in res["characteristics"].values()]
    res["overall"] = "FAIL" if "FAIL" in statuses else ("INSUFFICIENT DATA" if "INSUFFICIENT DATA" in statuses else "PASS")
    return res


def summary_text(protocol, res):
    lines = [f"Overall result: {res['overall']}", ""]
    for k, v in res["characteristics"].items():
        lines.append(f"{CHARACTERISTIC_NAMES[k]}: {v['status']}")
        for c in v["criteria"]:
            val = c["value"]
            val = f"{val:.4g}" if isinstance(val, float) else ("—" if val is None else str(val))
            mark = {True: "pass", False: "FAIL", None: "n/a"}[c["passed"]]
            lines.append(f"   [{mark}] {c['criterion']}: {val}   (criterion {c['limit']})" + (f"   {c['note']}" if c["note"] else ""))
    return "\n".join(lines)
