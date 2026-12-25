"""SpectraFind model files (.sfmodel): data only, never executable code.

The old .pkl/.joblib packages are Python pickles: opening one runs whatever code it contains, so a
model file received from someone else could take over the computer, and nothing showed whether it had
been changed. A .sfmodel file is a zip archive holding:

  manifest.json      model name, task, preprocessing recipe, T²/Q model, validation results, targets,
                     software version, creation time, and the SHA-256 of every other member
  estimator.skops    the fitted model, scaler and label encoder, in skops format: plain data, and only
                     the scikit-learn / XGBoost / SpectraFind types on the allow-list below are rebuilt
  network.keras      for neural networks: Keras's own format, loaded with safe_mode (no custom code)
  training_X.npy     calibration spectra (numeric arrays, loaded without pickle)
  training_y.npy     calibration reference values

On opening, every member is checked against its SHA-256 in the manifest, so a damaged or edited file is
refused. (The checksums show integrity, not who made the file; signed approvals come with the
electronic-signature work in compliance phase 3.)
"""

import hashlib
import io
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone

import numpy as np

FORMAT = "spectrafind-model"
FORMAT_VERSION = 1
EXTENSION = ".sfmodel"

TRUSTED_PREFIXES = ("sklearn.", "xgboost.core.Booster", "xgboost.sklearn.XGB", "core.models.")


class ModelFileError(Exception):
    pass


class KerasPredictor:
    """Wraps a Keras network so it predicts like a scikit-learn model."""

    def __init__(self, network):
        self.network = network

    def predict(self, X):
        out = np.asarray(self.network.predict(np.asarray(X, dtype=float), verbose=0))
        return out.ravel() if out.ndim == 2 and out.shape[1] == 1 else out


def _keras_network(model):
    if isinstance(model, KerasPredictor):
        return model.network
    if type(model).__module__.startswith("scikeras") and hasattr(model, "model_"):
        return model.model_
    if type(model).__module__.startswith(("keras", "tensorflow")):
        return model
    return None


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _npy(a):
    buf = io.BytesIO()
    np.save(buf, np.asarray(a), allow_pickle=False)
    return buf.getvalue()


def save(path, *, model, scaler=None, label_encoder=None, model_name, task, recipe, outlier_model=None,
         validation=None, metrics=None, targets=None, training_X=None, training_y=None, software="", extra=None):
    """Write a .sfmodel file. Raises ModelFileError if the model cannot be stored as data."""
    import skops.io as sio

    members = {}
    network = _keras_network(model)
    if network is not None:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "network.keras")
            network.save(p)
            with open(p, "rb") as f:
                members["network.keras"] = f.read()
        est = {"model": None, "scaler": scaler, "label_encoder": label_encoder}
        estimator_format = "keras"
    else:
        est = {"model": model, "scaler": scaler, "label_encoder": label_encoder}
        estimator_format = "skops"
    try:
        members["estimator.skops"] = sio.dumps(est)
    except Exception as e:
        raise ModelFileError(f"This model type cannot be saved as a data-only file: {e}") from e
    bad = [t for t in sio.get_untrusted_types(data=members["estimator.skops"]) if not t.startswith(TRUSTED_PREFIXES)]
    if bad:
        raise ModelFileError("This model contains object types SpectraFind does not save: " + ", ".join(bad))

    if training_X is not None:
        try:
            members["training_X.npy"] = _npy(np.asarray(training_X, dtype=float))
        except (TypeError, ValueError):
            pass
    if training_y is not None:
        try:
            members["training_y.npy"] = _npy(np.asarray(training_y, dtype=float))
        except (TypeError, ValueError):
            pass

    manifest = {
        "format": FORMAT, "format_version": FORMAT_VERSION, "software": software,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_name": model_name, "task": task, "estimator_format": estimator_format,
        "recipe": recipe, "outlier_model": outlier_model.to_dict() if outlier_model is not None else None,
        "validation": _jsonable(validation), "metrics": _jsonable(metrics), "targets": targets,
        "extra": _jsonable(extra or {}),
        "licence_tier": _licence_tier(),
        "files": {name: _sha(data) for name, data in members.items()},
    }
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=1))
        for name, data in members.items():
            z.writestr(name, data)
    os.replace(tmp, path)
    return manifest


def _licence_tier():
    from core import licence_tier
    return licence_tier.get_tier()


def load(path):
    """Open a .sfmodel file. Returns a dict with model, scaler, label_encoder, manifest, outlier_model, recipe."""
    import skops.io as sio
    from core.diagnostics import OutlierModel

    try:
        with zipfile.ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json"))
            if manifest.get("format") != FORMAT:
                raise ModelFileError("Not a SpectraFind model file.")
            if manifest.get("format_version", 0) > FORMAT_VERSION:
                raise ModelFileError("This model was saved by a newer SpectraFind. Please update the program.")
            members = {}
            for name, digest in manifest["files"].items():
                data = z.read(name)
                if _sha(data) != digest:
                    raise ModelFileError(f"The model file is damaged or was changed after saving ({name}).")
                members[name] = data
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as e:
        raise ModelFileError(f"Not a valid SpectraFind model file: {e}") from e

    untrusted = sio.get_untrusted_types(data=members["estimator.skops"])
    bad = [t for t in untrusted if not t.startswith(TRUSTED_PREFIXES)]
    if bad:
        raise ModelFileError("The model file contains object types that are not allowed: " + ", ".join(bad))
    est = sio.loads(members["estimator.skops"], trusted=untrusted)

    model = est.get("model")
    if manifest["estimator_format"] == "keras":
        import keras
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "network.keras")
            with open(p, "wb") as f:
                f.write(members["network.keras"])
            model = KerasPredictor(keras.saving.load_model(p, safe_mode=True, compile=False))

    def arr(name):
        return np.load(io.BytesIO(members[name]), allow_pickle=False) if name in members else None

    om = manifest.get("outlier_model")
    return {
        "model": model, "scaler": est.get("scaler"), "label_encoder": est.get("label_encoder"),
        "manifest": manifest, "recipe": manifest.get("recipe"),
        "outlier_model": OutlierModel.from_dict(om) if om else None,
        "model_name": manifest.get("model_name"), "task": manifest.get("task"),
        "training_data_X": arr("training_X.npy"), "training_data_y": arr("training_y.npy"),
    }


def load_legacy(path):
    """Open an old .pkl/.joblib package. Runs code from the file: only call after the user has confirmed."""
    if path.lower().endswith(".joblib"):
        import joblib
        return joblib.load(path)
    import pickle
    with open(path, "rb") as f:
        return pickle.load(f)


def _jsonable(o):
    if o is None or isinstance(o, (str, bool, int)):
        return o
    if isinstance(o, float):
        return None if np.isnan(o) else o
    if isinstance(o, np.generic):
        return _jsonable(o.item())
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return str(o)
