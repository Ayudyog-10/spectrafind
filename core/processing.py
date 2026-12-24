"""Preprocessing steps and the processing recipe.

Every change made to the training spectra is appended to a recipe as plain data, including anything
fitted on the training set (the MSC reference spectrum, PCA loadings). A saved model carries its
recipe, and prediction replays it on raw spectra, so new samples are processed exactly as the
calibration samples were.

A recipe is a dict: {"input_columns": int, "steps": [step, ...], "complete": bool, "notes": [...]}.
A step is a dict with an "op" key and that op's parameters.
"""

import numpy as np
from scipy.signal import savgol_filter

# ---------------------------------------------------------------- the operations


def row_center(X):
    """Subtract each spectrum's own mean (row-wise; not column mean-centering)."""
    return X - X.mean(axis=1, keepdims=True)


def unit_vector(X):
    norm = np.linalg.norm(X, axis=1, keepdims=True)
    norm[norm == 0] = 1
    return X / norm


def area_norm(X):
    s = X.sum(axis=1, keepdims=True)
    s[s == 0] = 1
    return X / s


def max_norm(X):
    m = X.max(axis=1, keepdims=True)
    m[m == 0] = 1
    return X / m


def snv(X):
    sd = X.std(axis=1, keepdims=True)
    sd[sd == 0] = 1
    return (X - X.mean(axis=1, keepdims=True)) / sd


def msc_fit(X):
    """MSC reference spectrum: mean of the row-centred training spectra."""
    return row_center(X).mean(axis=0)


def msc_apply(X, reference):
    reference = np.asarray(reference, dtype=float)
    Xc = row_center(X)
    out = np.empty_like(Xc)
    for i in range(Xc.shape[0]):
        slope, intercept = np.polyfit(reference, Xc[i], 1)
        out[i] = (Xc[i] - intercept) / slope
    return out


def savgol(X, window, poly):
    window, poly = int(window), int(poly)
    if window % 2 == 0:
        raise ValueError("Savitzky-Golay window length must be odd.")
    if poly >= window:
        raise ValueError("Savitzky-Golay polynomial order must be less than the window length.")
    if window > X.shape[1]:
        raise ValueError(f"Savitzky-Golay window ({window}) is longer than the spectrum ({X.shape[1]} points).")
    return savgol_filter(X, window_length=window, polyorder=poly, axis=1)


def deriv1(X):
    return np.diff(X, axis=1)


def deriv2(X):
    return np.diff(X, n=2, axis=1)


def pca_fit(X, n_components):
    """PCA loadings fitted on the training spectra (same result as sklearn PCA without whitening)."""
    n = int(max(1, min(n_components, X.shape[0], X.shape[1])))
    mean = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - mean, full_matrices=False)
    comps = vt[:n]
    # sklearn's sign convention, so scores match what users saw before
    signs = np.sign(comps[np.arange(n), np.argmax(np.abs(comps), axis=1)])
    signs[signs == 0] = 1
    return mean, comps * signs[:, None]


def pca_apply(X, mean, components):
    return (X - np.asarray(mean)) @ np.asarray(components).T


# ---------------------------------------------------------------- recipe

LABELS = {
    "select_columns": "Wavelength selection",
    "row_center": "Row centring",
    "unit_vector": "Unit vector",
    "area_norm": "Area normalisation",
    "max_norm": "Maximum normalisation",
    "snv": "SNV",
    "msc": "MSC",
    "savgol": "Savitzky-Golay",
    "deriv1": "1st derivative",
    "deriv2": "2nd derivative",
    "pca": "PCA",
}


def new_recipe(input_columns):
    return {"input_columns": int(input_columns), "steps": [], "complete": True, "notes": []}


def fit_step(op, X, **params):
    """Run one step on the training data and return (processed X, step dict with fitted values)."""
    X = np.asarray(X, dtype=float)
    step = {"op": op}
    if op == "msc":
        ref = msc_fit(X)
        step["reference"] = ref.tolist()
        return msc_apply(X, ref), step
    if op == "pca":
        mean, comps = pca_fit(X, params.get("n_components", 5))
        step.update(mean=mean.tolist(), components=comps.tolist())
        return pca_apply(X, mean, comps), step
    if op == "savgol":
        step.update(window=int(params["window"]), poly=int(params["poly"]))
    elif op == "select_columns":
        step["indices"] = [int(i) for i in params["indices"]]
    elif op not in LABELS:
        raise ValueError(f"Unknown preprocessing step: {op}")
    return apply_step(X, step), step


def apply_step(X, step):
    op = step["op"]
    if op == "select_columns":
        return X[:, step["indices"]]
    if op == "row_center":
        return row_center(X)
    if op == "unit_vector":
        return unit_vector(X)
    if op == "area_norm":
        return area_norm(X)
    if op == "max_norm":
        return max_norm(X)
    if op == "snv":
        return snv(X)
    if op == "msc":
        return msc_apply(X, step["reference"])
    if op == "savgol":
        return savgol(X, step["window"], step["poly"])
    if op == "deriv1":
        return deriv1(X)
    if op == "deriv2":
        return deriv2(X)
    if op == "pca":
        return pca_apply(X, step["mean"], step["components"])
    raise ValueError(f"Unknown preprocessing step: {op}")


def apply_recipe(recipe, X):
    """Replay a recipe on raw spectra (rows = samples, columns = the raw spectral columns)."""
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[None, :]
    if not recipe.get("complete", True):
        raise ValueError("This model's preprocessing was not fully recorded, so it cannot be applied to raw "
                         "spectra. Rebuild the model in SpectraFind 3.16 or later.")
    expected = recipe["input_columns"]
    if X.shape[1] != expected:
        raise ValueError(f"The spectra have {X.shape[1]} columns but the model was built from spectra with "
                         f"{expected} columns. Use the same instrument range and spectral columns.")
    for step in recipe["steps"]:
        X = apply_step(X, step)
    return X


def describe(recipe):
    steps = [LABELS.get(s["op"], s["op"]) + (f" (window {s['window']}, order {s['poly']})" if s["op"] == "savgol" else "")
             + (f" ({len(s['components'])} components)" if s["op"] == "pca" else "")
             + (f" ({len(s['indices'])} columns)" if s["op"] == "select_columns" else "")
             for s in recipe.get("steps", [])]
    return " → ".join(steps) if steps else "None (raw spectra)"
