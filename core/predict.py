"""Prediction with a loaded .sfmodel package: replay preprocessing, scale, predict, check T²/Q."""

import numpy as np

from core import processing as pr


def predict_package(pkg, raw):
    """Returns dict(pred: 2-D array (n, targets) or labels (n,), X_model, diag or None)."""
    recipe = pkg["recipe"]
    X = pr.apply_recipe(recipe, raw)
    scaler = pkg.get("scaler")
    Xm = scaler.transform(X) if scaler is not None else X
    pred = np.asarray(pkg["model"].predict(Xm))
    le = pkg.get("label_encoder")
    if pkg.get("task") == "classification" and le is not None and hasattr(le, "inverse_transform") and pred.ndim == 1:
        pred = le.inverse_transform(pred.astype(int))
    om = pkg.get("outlier_model")
    return {"pred": pred, "X_model": Xm, "diag": om.evaluate(Xm) if om is not None else None}
