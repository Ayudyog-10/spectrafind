"""`SpectraFind --selfcheck [report-file]`: load every library the app needs and run a tiny model with each
compiled one, without opening a window. Exit code 0 = all passed. Used by the release workflow on the built app
(after removing build-machine-only libraries) to prove the installer works on a clean computer."""

import os
import sys
import traceback


def _checks():
    import numpy as np
    X = np.random.default_rng(0).normal(size=(30, 6))
    y = X[:, 0] * 2 + X[:, 1]

    def sk():
        from sklearn.cross_decomposition import PLSRegression
        PLSRegression(2).fit(X, y)

    def xgb():
        import xgboost
        xgboost.XGBRegressor(n_estimators=5, max_depth=2).fit(X, y)

    def keras_():
        os.environ.setdefault("KERAS_BACKEND", "tensorflow")
        import keras
        m = keras.Sequential([keras.Input((6,)), keras.layers.Dense(1)])
        m.compile("adam", "mse")
        m.fit(X, y, epochs=1, verbose=0)

    def tk_libs():
        import tkinter  # noqa: F401
        import tkinterdnd2  # noqa: F401
        import tksheet  # noqa: F401

    def files():
        import reportlab  # noqa: F401
        import skops.io  # noqa: F401
        import openpyxl  # noqa: F401
        from core import readers, help_content  # noqa: F401
        from auth.agreement import load_eula
        assert "LICENCE AGREEMENT" in load_eula()

    def licence():
        from config import license_config as cfg
        assert cfg.load_public_key_pem().startswith(b"-----BEGIN PUBLIC KEY-----")
        assert cfg.LICENSE_SERVER_URL.startswith("https://"), "licence server URL missing"

    return [("scikit-learn", sk), ("xgboost", xgb), ("tensorflow/keras", keras_), ("tk libraries", tk_libs),
            ("reports and files", files), ("licence settings", licence)]


def main(argv):
    out = argv[argv.index("--selfcheck") + 1] if len(argv) > argv.index("--selfcheck") + 1 else None
    lines, ok = [], True
    for name, fn in _checks():
        try:
            fn()
            lines.append(f"PASS  {name}")
        except Exception:                                # noqa: BLE001
            ok = False
            lines.append(f"FAIL  {name}\n" + traceback.format_exc())
    report = "\n".join(lines) + f"\n{'SELFCHECK OK' if ok else 'SELFCHECK FAILED'}\n"
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(report)
    if sys.stderr:
        sys.stderr.write(report)
    return 0 if ok else 1
