"""Sample grouping, calibration/test splitting and validation statistics.

Statistics follow the usual definitions for multivariate calibration (ICH Q2(R2) characteristics as
they apply to multivariate procedures; ASTM E1655 / ISO 12099 bias and SEP):

  bias   = mean(pred - ref)
  SEP    = sqrt( sum((e - bias)^2) / (n - 1) )        standard error of prediction, bias removed
  RMSEP  = sqrt( mean(e^2) )                          (RMSEP^2 ≈ SEP^2 + bias^2)
  bias significance: t = |bias|·sqrt(n)/SEP compared with t(0.975, n-1)
  predicted-vs-reference regression: slope, intercept and 95 % confidence intervals
  (with replicate scans, the bias test and the regression use one mean per sample, since replicates of one
  sample are not independent; R², SEP and RMSEP use every measurement)
  repeatability: pooled SD of predictions within the same physical sample (needs a sample-ID column)
  detection / quantitation limit: 3.3·σ/S and 10·σ/S with σ = SD of predictions of blank samples
      (reference = 0) and S = slope of predicted vs reference; reported only when at least 3 blank
      measurements are present

All splitting and cross-validation keeps every measurement of one sample on the same side, so
replicate scans never inflate the test or CV results.
"""

import numpy as np
from scipy import stats
from sklearn.model_selection import GroupKFold, GroupShuffleSplit


# ---------------------------------------------------------------- grouping

def make_groups(sample_ids=None, y=None):
    """Integer group per row, and a sentence saying what the grouping is based on.

    With a sample-ID column, rows with the same ID are one sample. Without one, rows with an identical
    reference value are kept together: never splits replicates, but also holds together different
    samples that happen to share a value.
    """
    if sample_ids is not None and len(sample_ids):
        keys = [str(s).strip() for s in np.asarray(sample_ids, dtype=object).ravel()]
        basis = "sample ID"
    elif y is not None:
        y2 = np.asarray(y)
        y2 = y2.reshape(len(y2), -1)
        keys = [tuple(np.round(r.astype(float), 10)) if np.issubdtype(y2.dtype, np.number) else tuple(r) for r in y2]
        basis = "identical reference value (no sample-ID column)"
    else:
        raise ValueError("Need sample IDs or reference values to group measurements.")
    lookup = {}
    groups = np.array([lookup.setdefault(k, len(lookup)) for k in keys])
    return groups, basis


# ---------------------------------------------------------------- splitting

def kennard_stone(X, n_select):
    """Indices of n_select rows chosen by the Kennard–Stone algorithm (most representative/extreme first)."""
    X = np.asarray(X, dtype=float)
    n = X.shape[0]
    n_select = int(min(max(n_select, 2), n))
    d = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(-1))
    i, j = np.unravel_index(np.argmax(d), d.shape)
    selected = [int(i), int(j)]
    min_d = np.minimum(d[i], d[j])
    min_d[selected] = -1
    while len(selected) < n_select:
        k = int(np.argmax(min_d))
        selected.append(k)
        min_d = np.minimum(min_d, d[k])
        min_d[selected] = -1
    return np.array(selected)


def split(X, groups, test_size=0.2, method="random", seed=42):
    """Calibration/test split by sample. Returns (train_idx, test_idx), both sorted.

    method "random": random samples go to the test set.
    method "kennard_stone": Kennard–Stone picks the calibration samples on their mean spectra, so the
    calibration set spans the spectral space and the test set falls inside it (ASTM E1655 practice).
    """
    X = np.asarray(X, dtype=float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    if len(uniq) < 3:
        raise ValueError(f"Only {len(uniq)} distinct samples: at least 3 are needed for a calibration/test split.")
    if not 0 < float(test_size) < 1:
        raise ValueError("Test data size must be a fraction between 0 and 1 (for example 0.2).")
    n_test = int(round(len(uniq) * float(test_size)))
    n_test = min(max(n_test, 1), len(uniq) - 2)
    if method == "kennard_stone":
        means = np.vstack([X[groups == g].mean(axis=0) for g in uniq])
        cal = set(uniq[kennard_stone(means, len(uniq) - n_test)])
        train_mask = np.array([g in cal for g in groups])
    elif method == "random":
        gss = GroupShuffleSplit(n_splits=1, test_size=n_test, random_state=seed)
        tr, _ = next(gss.split(X, groups=groups))
        train_mask = np.zeros(len(groups), bool)
        train_mask[tr] = True
    else:
        raise ValueError(f"Unknown split method: {method}")
    return np.flatnonzero(train_mask), np.flatnonzero(~train_mask)


def group_cv(groups, n_splits=5):
    """Cross-validation folds (list of (train, test) index arrays) that never split a sample."""
    groups = np.asarray(groups)
    k = int(min(n_splits, len(np.unique(groups))))
    if k < 2:
        raise ValueError("At least 2 distinct samples are needed for cross-validation.")
    return list(GroupKFold(n_splits=k).split(np.zeros(len(groups)), groups=groups))


# ---------------------------------------------------------------- statistics

def _as_2d(a):
    a = np.asarray(a, dtype=float)
    return a.reshape(len(a), -1)


def regression_report(y_ref, y_pred, sample_ids=None, blank_level=0.0):
    """Validation statistics, one dict per target column."""
    R, P = _as_2d(y_ref), _as_2d(y_pred)
    if R.shape != P.shape:
        raise ValueError(f"Reference {R.shape} and prediction {P.shape} shapes differ.")
    ids = None if sample_ids is None else np.asarray([str(s) for s in np.asarray(sample_ids, dtype=object).ravel()])
    return [_one_target(R[:, j], P[:, j], ids, blank_level) for j in range(R.shape[1])]


def _one_target(ref, pred, ids, blank_level):
    n = len(ref)
    e = pred - ref
    bias = float(e.mean())
    sep = float(np.sqrt(((e - bias) ** 2).sum() / (n - 1))) if n > 1 else float("nan")
    rmsep = float(np.sqrt((e ** 2).mean()))
    ss_tot = ((ref - ref.mean()) ** 2).sum()
    r2 = float(1 - (e ** 2).sum() / ss_tot) if ss_tot > 0 else float("nan")
    out = dict(n=n, n_samples=int(len(np.unique(ids))) if ids is not None else None,
               range_min=float(ref.min()), range_max=float(ref.max()),
               bias=bias, sep=sep, rmsep=rmsep, r2=r2)

    # Replicate scans of one sample are not independent: tests and confidence intervals use sample means
    # (one point per sample) when sample IDs show replicates.
    r_t, p_t = ref, pred
    if ids is not None and len(np.unique(ids)) < n:
        uniq, inv = np.unique(ids, return_inverse=True)
        cnt = np.bincount(inv)
        r_t, p_t = np.bincount(inv, weights=ref) / cnt, np.bincount(inv, weights=pred) / cnt
        out["tests_on"] = f"means of {len(uniq)} samples"
    nt = len(r_t)
    e_t = p_t - r_t

    # bias significance
    sep_t = float(e_t.std(ddof=1)) if nt > 1 else 0.0
    if nt > 2 and sep_t > 0:
        t = abs(e_t.mean()) * np.sqrt(nt) / sep_t
        tc = float(stats.t.ppf(0.975, nt - 1))
        out.update(bias_t=float(t), bias_t_crit=tc, bias_significant=bool(t > tc))

    # predicted-vs-reference regression
    if nt > 2 and np.ptp(r_t) > 0:
        lr = stats.linregress(r_t, p_t)
        tc = float(stats.t.ppf(0.975, nt - 2))
        out.update(slope=float(lr.slope), intercept=float(lr.intercept),
                   slope_ci=(float(lr.slope - tc * lr.stderr), float(lr.slope + tc * lr.stderr)),
                   intercept_ci=(float(lr.intercept - tc * lr.intercept_stderr),
                                 float(lr.intercept + tc * lr.intercept_stderr)))

    # recovery (only where the reference is not zero)
    nz = np.abs(ref) > 1e-12
    if nz.any():
        rec = pred[nz] / ref[nz] * 100
        out["recovery_mean"] = float(rec.mean())
        levels = np.unique(np.round(ref[nz], 10))
        if len(levels) <= 12:
            out["recovery_by_level"] = [
                (float(lv), int(m.sum()), float((pred[m] / ref[m] * 100).mean()))
                for lv in levels for m in [np.isclose(ref, lv) & nz]]

    # repeatability from replicate measurements of the same sample
    if ids is not None:
        uniq, inv = np.unique(ids, return_inverse=True)
        counts = np.bincount(inv)
        if (counts > 1).any():
            means = np.bincount(inv, weights=pred) / counts
            dof = n - len(uniq)
            sd = float(np.sqrt(((pred - means[inv]) ** 2).sum() / dof))
            gm = float(pred.mean())
            out.update(repeat_sd=sd, repeat_rsd=float(sd / gm * 100) if gm else float("nan"),
                       repeat_samples=int((counts > 1).sum()), repeat_dof=int(dof))

    # detection / quantitation limits from blank samples
    blanks = np.isclose(ref, blank_level)
    if blanks.sum() >= 3 and out.get("slope", 0) > 0:
        sd_b = float(pred[blanks].std(ddof=1))
        out.update(dl=3.3 * sd_b / out["slope"], ql=10 * sd_b / out["slope"], n_blanks=int(blanks.sum()))
    return out


def classification_report(y_true, y_pred):
    y_true = np.asarray(y_true).astype(str).ravel()
    y_pred = np.asarray(y_pred).astype(str).ravel()
    labels = sorted(set(y_true) | set(y_pred))
    cm = np.array([[int(((y_true == a) & (y_pred == b)).sum()) for b in labels] for a in labels])
    return dict(n=len(y_true), accuracy=float((y_true == y_pred).mean()), labels=labels, confusion=cm.tolist())


# ---------------------------------------------------------------- text

def _f(x, d=4):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}g}" if abs(x) >= 1e4 or (x and abs(x) < 1e-3) else f"{x:.{d}f}"


def format_regression(reports, title, grouping=None, target_names=None):
    """Plain-text block for message boxes and PDF reports."""
    lines = [title]
    if grouping:
        lines.append(f"Samples kept together by: {grouping}")
    for j, r in enumerate(reports):
        name = target_names[j] if target_names and j < len(target_names) else (f"Target {j + 1}" if len(reports) > 1 else None)
        if name:
            lines.append(f"\n[{name}]")
        ns = f" from {r['n_samples']} samples" if r.get("n_samples") else ""
        lines += [f"Measurements: {r['n']}{ns}",
                  f"Range evaluated (reference): {_f(r['range_min'])} to {_f(r['range_max'])}",
                  f"R²: {_f(r['r2'])}   RMSEP: {_f(r['rmsep'])}   SEP: {_f(r['sep'])}",
                  f"Bias: {_f(r['bias'])}" + (
                      f"  ({'significant' if r['bias_significant'] else 'not significant'}: t = {_f(r['bias_t'], 3)}, "
                      f"t crit = {_f(r['bias_t_crit'], 3)}" + (f", on {r['tests_on']}" if r.get("tests_on") else "") + ")"
                      if "bias_t" in r else "")]
        if "slope" in r:
            lines.append(f"Predicted vs reference: slope {_f(r['slope'])} (95% CI {_f(r['slope_ci'][0])} to "
                         f"{_f(r['slope_ci'][1])}), intercept {_f(r['intercept'])} (95% CI {_f(r['intercept_ci'][0])} "
                         f"to {_f(r['intercept_ci'][1])})")
        if "recovery_mean" in r:
            lines.append(f"Mean recovery: {_f(r['recovery_mean'], 2)} %")
            for lv, k, rec in r.get("recovery_by_level", []):
                lines.append(f"    at {_f(lv)}: {_f(rec, 2)} % (n = {k})")
        if "repeat_sd" in r:
            lines.append(f"Repeatability (pooled SD of replicates): {_f(r['repeat_sd'])}  RSD {_f(r['repeat_rsd'], 2)} %"
                         f"  ({r['repeat_samples']} samples with replicates, {r['repeat_dof']} degrees of freedom)")
        else:
            lines.append("Repeatability: not estimated (needs a sample-ID column with replicate measurements)")
        if "dl" in r:
            lines.append(f"Detection limit: {_f(r['dl'])}   Quantitation limit: {_f(r['ql'])}  "
                         f"(from {r['n_blanks']} blank measurements)")
        else:
            lines.append("Detection/quantitation limits: not estimated (needs at least 3 blank measurements, reference = 0)")
    lines.append("\nNot assessed here: specificity (test interferent and placebo samples), intermediate precision "
                 "(days, analysts, instruments) and robustness (deliberate method changes). See docs/REGULATORY_COMPLIANCE.md.")
    return "\n".join(lines)


def format_classification(rep, title):
    lines = [title, f"Measurements: {rep['n']}", f"Accuracy: {rep['accuracy'] * 100:.2f} %", "Confusion matrix (rows = true, columns = predicted):"]
    w = max(len(s) for s in rep["labels"] + ["true"]) + 2
    lines.append("".ljust(w) + "".join(s.ljust(w) for s in rep["labels"]))
    for a, row in zip(rep["labels"], rep["confusion"]):
        lines.append(a.ljust(w) + "".join(str(v).ljust(w) for v in row))
    return "\n".join(lines)
