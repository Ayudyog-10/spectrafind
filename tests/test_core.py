"""Tests for the calculation core (core/). Run from the project root: python -m unittest tests.test_core -v"""

import importlib.util
import os
import tempfile
import unittest
import zipfile

import numpy as np
from scipy import stats
from sklearn.cross_decomposition import PLSRegression
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from core import processing as pr
from core import validation as va
from core.diagnostics import OutlierModel
from core import model_store as ms
from core.models import SIMCAClassifier

RNG = np.random.default_rng(7)


def spectra(n=60, p=120, rng=RNG):
    """Synthetic NIR-like spectra: two Gaussian bands whose heights follow a concentration, plus baseline."""
    x = np.linspace(0, 1, p)
    conc = rng.uniform(1, 10, n)
    other = rng.uniform(0, 5, n)
    X = (conc[:, None] * np.exp(-((x - 0.3) / 0.05) ** 2) + other[:, None] * np.exp(-((x - 0.7) / 0.08) ** 2)
         + rng.uniform(0.5, 1.5, n)[:, None] * (1 + 0.2 * x) + rng.normal(0, 0.01, (n, p)))
    return X, conc


class ProcessingTest(unittest.TestCase):
    def build(self, X, ops):
        recipe, data = pr.new_recipe(X.shape[1]), X.copy()
        for op, kw in ops:
            data, step = pr.fit_step(op, data, **kw)
            recipe["steps"].append(step)
        return recipe, data

    def test_replay_reproduces_training_processing(self):
        X, _ = spectra()
        ops = [("select_columns", {"indices": list(range(10, 110))}), ("msc", {}), ("savgol", {"window": 11, "poly": 2}),
               ("deriv1", {}), ("snv", {}), ("pca", {"n_components": 6})]
        recipe, data = self.build(X, ops)
        np.testing.assert_allclose(pr.apply_recipe(recipe, X), data, atol=1e-10)
        self.assertEqual(data.shape, (60, 6))

    def test_new_samples_use_training_parameters(self):
        X, _ = spectra()
        recipe, data = self.build(X[:40], [("msc", {}), ("pca", {"n_components": 4})])
        # one new spectrum processed alone gives the same result as when it is processed with others
        alone = pr.apply_recipe(recipe, X[45:46])
        together = pr.apply_recipe(recipe, X[40:])
        np.testing.assert_allclose(alone[0], together[5], atol=1e-10)
        # old behaviour (refitting PCA on the prediction set) would give different scores
        refit = PCA(4).fit_transform(pr.msc_apply(X[40:], recipe["steps"][0]["reference"]))
        self.assertFalse(np.allclose(refit, together, atol=1e-3))

    def test_pca_matches_sklearn(self):
        X, _ = spectra()
        mean, comps = pr.pca_fit(X, 5)
        np.testing.assert_allclose(np.abs(pr.pca_apply(X, mean, comps)), np.abs(PCA(5).fit_transform(X)), atol=1e-8)

    def test_wrong_column_count_and_incomplete_recipe(self):
        X, _ = spectra()
        recipe, _ = self.build(X, [("snv", {})])
        with self.assertRaisesRegex(ValueError, "120 columns"):
            pr.apply_recipe(recipe, X[:, :100])
        recipe["complete"] = False
        with self.assertRaisesRegex(ValueError, "not fully recorded"):
            pr.apply_recipe(recipe, X)

    def test_savgol_checks(self):
        X, _ = spectra()
        with self.assertRaisesRegex(ValueError, "odd"):
            pr.fit_step("savgol", X, window=10, poly=2)


class ValidationTest(unittest.TestCase):
    def test_groups(self):
        g, basis = va.make_groups(["A", "A", "B", " B", "C"])
        self.assertEqual(list(g), [0, 0, 1, 1, 2])
        self.assertEqual(basis, "sample ID")
        g, basis = va.make_groups(None, np.array([[1.0], [1.0], [2.0]]))
        self.assertEqual(list(g), [0, 0, 1])
        self.assertIn("no sample-ID", basis)

    def test_split_and_cv_never_separate_replicates(self):
        X, _ = spectra(90)
        ids = np.repeat(np.arange(30), 3)
        for method in ("random", "kennard_stone"):
            tr, te = va.split(X, ids, 0.25, method)
            self.assertFalse(set(ids[tr]) & set(ids[te]), method)
            self.assertEqual(len(set(ids[te])), 8)          # round(30 * 0.25)
            self.assertEqual(len(tr) + len(te), 90)
        for tr, te in va.group_cv(ids, 5):
            self.assertFalse(set(ids[tr]) & set(ids[te]))

    def test_kennard_stone_takes_extremes(self):
        X = np.array([[0.0], [10.0], [5.0], [4.9], [5.1], [0.1], [9.9]])
        sel = va.kennard_stone(X, 3)
        self.assertEqual(set(sel[:2]), {0, 1})
        self.assertIn(sel[2], (2, 3, 4))

    def test_regression_statistics(self):
        rng = np.random.default_rng(1)
        ref = np.repeat(np.linspace(1, 10, 40), 3)
        ids = np.repeat(np.arange(40), 3)
        sample_err = np.repeat(rng.normal(0, 0.2, 40), 3)
        pred = ref + 0.05 + sample_err + rng.normal(0, 0.1, 120)
        r = va.regression_report(ref, pred, ids)[0]
        e = pred - ref
        self.assertAlmostEqual(r["bias"], e.mean())
        self.assertAlmostEqual(r["sep"], e.std(ddof=1))
        self.assertAlmostEqual(r["rmsep"] ** 2, r["sep"] ** 2 * 119 / 120 + r["bias"] ** 2)
        self.assertLess(r["slope_ci"][0], 1)
        self.assertGreater(r["slope_ci"][1], 1)
        self.assertAlmostEqual(r["repeat_sd"], 0.1, delta=0.03)       # within-sample scatter only
        self.assertEqual((r["n_samples"], r["repeat_samples"], r["repeat_dof"]), (40, 40, 80))
        em = e.reshape(40, 3).mean(axis=1)                            # tests use one mean per sample
        self.assertAlmostEqual(r["bias_t"], abs(em.mean()) * np.sqrt(40) / em.std(ddof=1))
        self.assertAlmostEqual(r["bias_t_crit"], stats.t.ppf(0.975, 39))
        self.assertEqual(r["tests_on"], "means of 40 samples")
        r1 = va.regression_report(ref, pred)[0]                       # without IDs: every measurement
        self.assertAlmostEqual(r1["bias_t"], abs(e.mean()) * np.sqrt(120) / e.std(ddof=1))
        self.assertNotIn("dl", r)
        text = va.format_regression([r], "Test set", "sample ID")
        self.assertIn("Repeatability (pooled SD", text)
        self.assertIn("Detection/quantitation limits: not estimated", text)
        self.assertNotIn("Robustness", text.split("Not assessed")[0])

    def test_detection_limit_from_blanks_and_zero_reference(self):
        ref = np.r_[np.zeros(6), np.linspace(1, 5, 20)]
        pred = ref + np.r_[[0.1, -0.1, 0.05, -0.05, 0.0, 0.02], np.zeros(20)]
        r = va.regression_report(ref, pred)[0]
        sd = pred[:6].std(ddof=1)
        self.assertAlmostEqual(r["dl"], 3.3 * sd / r["slope"])
        self.assertAlmostEqual(r["ql"], 10 * sd / r["slope"])
        self.assertTrue(np.isfinite(r["recovery_mean"]))               # blanks skipped, no division by zero

    def test_multi_target_and_classification(self):
        ref = np.c_[np.arange(10.0), np.arange(10.0) * 2]
        self.assertEqual(len(va.regression_report(ref, ref + 0.1)), 2)
        c = va.classification_report(["a", "a", "b", "b"], ["a", "b", "b", "b"])
        self.assertEqual(c["accuracy"], 0.75)
        self.assertEqual(c["confusion"], [[1, 1], [0, 2]])


class DiagnosticsTest(unittest.TestCase):
    def test_limits_flag_unusual_spectra(self):
        X, _ = spectra(200, rng=np.random.default_rng(3))
        sc = StandardScaler().fit(X[:150])
        om = OutlierModel.fit(sc.transform(X[:150]))
        fresh = om.evaluate(sc.transform(X[150:]))
        self.assertLess(fresh["outside"].mean(), 0.25)            # in-distribution: few flags
        x = np.linspace(0, 1, X.shape[1])
        new_band = X[150:160] + 3 * np.exp(-((x - 0.5) / 0.03) ** 2)  # a component never seen in calibration
        self.assertTrue(om.evaluate(sc.transform(new_band))["q_over"].all())
        extreme = X[150:155].copy()
        extreme += 40 * np.exp(-((x - 0.3) / 0.05) ** 2)           # far beyond calibrated concentration
        self.assertTrue(om.evaluate(sc.transform(extreme))["outside"].all())
        round_trip = OutlierModel.from_dict(om.to_dict())
        np.testing.assert_allclose(round_trip.evaluate(sc.transform(X))["t2"], om.evaluate(sc.transform(X))["t2"])

    def test_t2_limit_formula(self):
        X, _ = spectra(50)
        om = OutlierModel.fit(X, n_components=3)
        n, k = 50, 3
        self.assertAlmostEqual(om.t2_limits[0.05], k * (n * n - 1) / (n * (n - k)) * stats.f.ppf(0.95, k, n - k))


class EvilThing:
    pass


class ModelStoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        X, y = spectra()
        self.X, self.y = X, y
        self.recipe = pr.new_recipe(X.shape[1])
        Xp, step = pr.fit_step("snv", X)
        self.recipe["steps"].append(step)
        self.scaler = StandardScaler().fit(Xp)
        self.Xs = self.scaler.transform(Xp)

    def save(self, model, name="m.sfmodel", **kw):
        p = os.path.join(self.dir, name)
        ms.save(p, model=model, scaler=self.scaler, model_name="test", task="regression", recipe=self.recipe,
                outlier_model=OutlierModel.fit(self.Xs), training_X=self.X, training_y=self.y, software="SpectraFind test", **kw)
        return p

    def test_round_trip_predicts_identically(self):
        pls = PLSRegression(4).fit(self.Xs, self.y)
        p = self.save(pls, validation={"rmsep": np.float64(0.1)})
        m = ms.load(p)
        Xn = m["scaler"].transform(pr.apply_recipe(m["recipe"], self.X))
        np.testing.assert_allclose(m["model"].predict(Xn), pls.predict(self.Xs))
        self.assertEqual(m["manifest"]["validation"]["rmsep"], 0.1)
        self.assertEqual(m["training_data_X"].shape, self.X.shape)
        self.assertEqual(m["outlier_model"].n_components, OutlierModel.fit(self.Xs).n_components)

    def test_changed_file_is_refused(self):
        p = self.save(PLSRegression(2).fit(self.Xs, self.y))
        tampered = os.path.join(self.dir, "t.sfmodel")
        with zipfile.ZipFile(p) as zin, zipfile.ZipFile(tampered, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "training_y.npy":
                    data = data[:-8] + b"\x00" * 8
                zout.writestr(item, data)
        with self.assertRaisesRegex(ms.ModelFileError, "damaged or was changed"):
            ms.load(tampered)

    def test_unknown_types_are_not_saved(self):
        with self.assertRaises(ms.ModelFileError):
            self.save(EvilThing())

    def test_simca_and_xgboost(self):
        from xgboost import XGBRegressor
        labels = np.where(self.y > 5, "high", "low")
        simca = SIMCAClassifier(3).fit(self.Xs, labels)
        m = ms.load(self.save(simca, "s.sfmodel"))
        np.testing.assert_array_equal(m["model"].predict(self.Xs), simca.predict(self.Xs))
        xgb = XGBRegressor(n_estimators=20).fit(self.Xs, self.y)
        m = ms.load(self.save(xgb, "x.sfmodel"))
        np.testing.assert_allclose(m["model"].predict(self.Xs), xgb.predict(self.Xs), rtol=1e-6)

    @unittest.skipUnless(importlib.util.find_spec("scikeras"), "TensorFlow/SciKeras not installed")
    def test_neural_network(self):
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
        import keras
        from scikeras.wrappers import KerasRegressor

        def build():
            net = keras.Sequential([keras.Input((self.Xs.shape[1],)), keras.layers.Dense(8, activation="relu"), keras.layers.Dense(1)])
            net.compile(optimizer="adam", loss="mse")
            return net
        reg = KerasRegressor(model=build, epochs=3, verbose=0).fit(self.Xs, self.y)
        m = ms.load(self.save(reg, "n.sfmodel"))
        np.testing.assert_allclose(m["model"].predict(self.Xs), reg.predict(self.Xs), rtol=1e-5, atol=1e-5)
        self.assertEqual(m["manifest"]["estimator_format"], "keras")


if __name__ == "__main__":
    unittest.main()
