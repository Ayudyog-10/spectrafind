"""Tests for the ICH Q2(R2) validation module: protocol locking, evaluation, DD-SIMCA, report."""

import copy
import os
import tempfile
import unittest

import numpy as np
import pandas as pd

from core import protocol as pt
from core import q2r2
from core.models import DDSIMCAClassifier, NOT_IDENTIFIED


def ready_protocol(over=None):
    p = pt.default_protocol()
    p.update(title="Assay of API by NIR", purpose="Release assay of tablets", model_sha256="abc", range_low=80,
             range_high=120)
    p["criteria"]["specificity"]["placebo_max_abs"] = 2.0
    p["criteria"]["specificity"]["interferent_max_abs_bias"] = 3.0
    p["criteria"]["accuracy"]["rmsep_max"] = 2.0
    p["criteria"]["limits"].update(enabled=True, ql_max=5.0)
    p["criteria"]["robustness"].update(enabled=True, max_abs_diff=1.0)
    for k, v in (over or {}).items():
        p["criteria"][k[0]][k[1]] = v
    return pt.lock(p, "Analyst A")


def dataset(rng, day_sd=0.3, rep_sd=0.4, robust_shift=0.0):
    rows = []
    levels = [80, 90, 100, 110, 120]
    for li, lv in enumerate(levels):
        for s in range(2):
            sid, ref = f"L{li}S{s}", lv + rng.normal(0, 0.5)
            for day in ("D1", "D2", "D3"):
                d_eff = rng.normal(0, day_sd)
                for r in range(3):
                    rows.append(dict(SampleID=sid, Reference=ref, Type="sample", Day=day, Robustness="nominal",
                                     pred=ref + d_eff + rng.normal(0, rep_sd)))
    for i in range(4):
        rows.append(dict(SampleID=f"P{i}", Reference=0, Type="placebo", Day="D1", Robustness="nominal", pred=rng.normal(0, 0.3)))
        rows.append(dict(SampleID=f"B{i}", Reference=0, Type="blank", Day="D1", Robustness="nominal", pred=rng.normal(0, 0.2)))
    rows.append(dict(SampleID="I1", Reference=100, Type="interferent", Day="D1", Robustness="nominal", pred=100.5))
    for s in ("L2S0", "L2S1"):
        ref = [r for r in rows if r["SampleID"] == s][0]["Reference"]
        rows.append(dict(SampleID=s, Reference=ref, Type="sample", Day="D1", Robustness="temp +5C", pred=ref + robust_shift))
    df = pd.DataFrame(rows)
    pred = df.pop("pred").values
    spectra = pd.DataFrame(np.zeros((len(df), 4)), columns=["w1", "w2", "w3", "w4"])
    return pd.concat([df, spectra], axis=1), pred


class ProtocolTest(unittest.TestCase):
    def test_lock_requires_complete_protocol_and_detects_changes(self):
        p = pt.default_protocol()
        self.assertTrue(pt.problems(p))
        with self.assertRaises(pt.ProtocolError):
            pt.lock(p, "A")
        q = ready_protocol()
        self.assertTrue(pt.verify(q))
        changed = copy.deepcopy(q)
        changed["criteria"]["accuracy"]["recovery_min"] = 90
        self.assertFalse(pt.verify(changed))
        path = os.path.join(tempfile.mkdtemp(), "p.json")
        pt.save(path, changed)
        with self.assertRaisesRegex(pt.ProtocolError, "changed after it was locked"):
            pt.load(path)
        pt.save(path, q)
        self.assertTrue(pt.verify(pt.load(path)))

    def test_lock_needs_name(self):
        p = ready_protocol()
        p["lock"] = None
        with self.assertRaisesRegex(pt.ProtocolError, "name"):
            pt.lock(p, " ")


class EvaluationTest(unittest.TestCase):
    def run_eval(self, protocol, rng=None, **kw):
        df, pred = dataset(rng or np.random.default_rng(5), **kw)
        data, raw = q2r2.parse_table(df, 4)
        self.assertEqual(raw.shape, (len(df), 4))
        inside = np.ones(len(df), bool)
        inside[df["Type"].values == "interferent"] = False
        return q2r2.evaluate(protocol, data, pred, {"outside": ~inside}), data

    def test_all_characteristics_pass_on_good_data(self):
        res, data = self.run_eval(ready_protocol())
        statuses = {k: v["status"] for k, v in res["characteristics"].items()}
        self.assertEqual(set(statuses.values()), {"PASS"}, q2r2.summary_text(None, res))
        self.assertEqual(res["overall"], "PASS")
        self.assertEqual(data["factors"], ["Day"])
        self.assertLess(res["repeatability"]["rsd"], res["intermediate_precision"]["rsd"] + 1e-9)

    def test_failures_and_insufficient_data(self):
        res, _ = self.run_eval(ready_protocol({("repeatability", "rsd_max"): 0.05}))
        self.assertEqual(res["characteristics"]["repeatability"]["status"], "FAIL")
        self.assertEqual(res["overall"], "FAIL")
        res, _ = self.run_eval(ready_protocol(), robust_shift=3.0)
        self.assertEqual(res["characteristics"]["robustness"]["status"], "FAIL")
        df, pred = dataset(np.random.default_rng(1))
        keep = ~df["SampleID"].str.match(r"L[2-4]|L[01]S1")   # only 2 reference levels left
        data, _ = q2r2.parse_table(df[keep].reset_index(drop=True), 4)
        res = q2r2.evaluate(ready_protocol(), data, pred[keep.values], None)
        acc = res["characteristics"]["accuracy"]["criteria"][0]
        self.assertFalse(acc["passed"])
        self.assertIsNone(res["characteristics"]["specificity"]["criteria"][1]["passed"])   # no T²/Q available

    def test_variance_components_recover_simulated_values(self):
        rng = np.random.default_rng(2)
        ids, cond, pred = [], [], []
        for s in range(60):
            for d in range(4):
                eff = rng.normal(0, 1.0)
                for r in range(3):
                    ids.append(f"S{s}"); cond.append(f"D{d}"); pred.append(100 + eff + rng.normal(0, 0.5))
        ids, cond, pred = map(np.array, (ids, cond, pred))
        ip = q2r2.intermediate_precision(ids, cond, pred)
        rp = q2r2.repeatability(ids, cond, pred)
        self.assertAlmostEqual(rp["rsd"], 0.5, delta=0.05)
        self.assertAlmostEqual(ip["rsd"], np.sqrt(1.0 + 0.25), delta=0.15)
        self.assertAlmostEqual(ip["rsd_r"], 0.5, delta=0.05)

    def test_parse_errors(self):
        df, _ = dataset(np.random.default_rng(0))
        bad = df.copy()
        bad.loc[0, "Type"] = "standard"
        with self.assertRaisesRegex(q2r2.DataError, "Unknown Type"):
            q2r2.parse_table(bad, 4)
        with self.assertRaisesRegex(q2r2.DataError, "SampleID"):
            q2r2.parse_table(df.drop(columns="SampleID"), 4)


class IdentificationTest(unittest.TestCase):
    def test_ddsimca_and_qualitative_evaluation(self):
        rng = np.random.default_rng(4)
        def make(center, n):
            return center + rng.normal(0, 1, (n, 15)) @ np.diag(np.linspace(1, 0.1, 15))
        A, B, C = np.zeros(15), np.r_[np.full(7, 3.0), np.zeros(8)], np.r_[np.zeros(8), np.full(7, 4.0)]
        m = DDSIMCAClassifier(3, alpha=0.05).fit(np.vstack([make(A, 150), make(B, 150)]), ["A"] * 150 + ["B"] * 150)
        self.assertGreater((m.predict(make(A, 500)) == "A").mean(), 0.85)
        self.assertEqual((m.predict(make(C, 200)) == NOT_IDENTIFIED).mean(), 1.0)

        Xpos, Xneg = np.vstack([make(A, 20), make(B, 20)]), make(C, 20)
        pred = m.predict(np.vstack([Xpos, Xneg]))
        p = pt.default_protocol("qualitative")
        p.update(title="ID of excipients", purpose="Incoming identity test", model_sha256="x")
        p = pt.lock(p, "QC")
        data = {"type": np.array(["positive"] * 40 + ["negative"] * 20), "expected": np.array(["A"] * 20 + ["B"] * 20 + [""] * 20),
                "ids": np.arange(60).astype(str), "factors": [], "ignored": []}
        res = q2r2.evaluate(p, data, pred, None)
        crit = res["characteristics"]["identification"]["criteria"]
        self.assertGreaterEqual(crit[0]["value"], 80)
        self.assertEqual(crit[1]["value"], 100.0)


class ReportTest(unittest.TestCase):
    def test_pdf_is_written(self):
        from core import report
        res, data = EvaluationTest().run_eval(ready_protocol())
        path = os.path.join(tempfile.mkdtemp(), "r.pdf")
        rows = [dict(SampleID=i, Type=t, Reference=r, Predicted=1.0, Inside="yes")
                for i, t, r in zip(data["ids"], data["type"], data["ref"])]
        report.build(path, protocol=ready_protocol(), results=res, model_manifest={"model_name": "PLS", "task": "regression"},
                     model_path="m.sfmodel", model_sha256="0" * 64, data_path="d.xlsx", data_sha256="1" * 64,
                     rows=rows, software="SpectraFind test", run_by="Tester")
        with open(path, "rb") as f:
            head = f.read(5)
        self.assertEqual(head, b"%PDF-")
        self.assertGreater(os.path.getsize(path), 5000)


if __name__ == "__main__":
    unittest.main()
