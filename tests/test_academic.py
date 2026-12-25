"""Academic licence marking: PDF reports and model files say the licence is academic (non-commercial)."""

import json
import os
import tempfile
import unittest
import zipfile

import numpy as np

from core import licence_tier


class AcademicMarkingTest(unittest.TestCase):
    def tearDown(self):
        licence_tier.set_tier("standard")

    def test_tier_switch(self):
        licence_tier.set_tier("academic")
        self.assertTrue(licence_tier.is_academic())
        licence_tier.set_tier("anything else")
        self.assertEqual(licence_tier.get_tier(), "standard")

    def _report(self, d, name):
        from reportlab import rl_config
        from core import brand_pdf
        rl_config.pageCompression = 0
        path = os.path.join(d, name)
        brand_pdf.text_report(path, "PLS Model Report", "Model: PLS\nRMSEP: 0.12\n\nSome text.", kind="MOD")
        with open(path, "rb") as f:
            return f.read()

    def test_pdf_marked_only_under_academic_licence(self):
        with tempfile.TemporaryDirectory() as d:
            plain = self._report(d, "standard.pdf")
            licence_tier.set_tier("academic")
            marked = self._report(d, "academic.pdf")
        self.assertNotIn(b"ACADEMIC LICENCE", plain)
        self.assertIn(b"ACADEMIC LICENCE - NOT FOR COMMERCIAL USE", marked)
        self.assertIn(b"Academic licence - not for commercial use", marked)

    def test_model_file_records_tier(self):
        from sklearn.cross_decomposition import PLSRegression
        from core import model_store
        X = np.random.default_rng(1).normal(size=(20, 5))
        y = X[:, 0] + 0.1 * X[:, 1]
        model = PLSRegression(2).fit(X, y)
        with tempfile.TemporaryDirectory() as d:
            for tier in ("academic", "standard"):
                licence_tier.set_tier(tier)
                path = os.path.join(d, f"{tier}.sfmodel")
                model_store.save(path, model=model, model_name="PLS", task="regression", recipe={})
                with zipfile.ZipFile(path) as z:
                    self.assertEqual(json.loads(z.read("manifest.json"))["licence_tier"], tier)


if __name__ == "__main__":
    unittest.main()
