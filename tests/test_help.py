"""Help centre content: structure, page mapping, search, Markdown and PDF manual, licence texts."""

import os
import re
import tempfile
import unittest

from core import help_content as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = {"p", "h", "steps", "bullets", "tip", "warn", "table"}


class TestHelpContent(unittest.TestCase):
    def test_structure(self):
        ids = [s["id"] for s in H.MANUAL]
        self.assertEqual(len(ids), len(set(ids)), "duplicate section ids")
        for s in H.MANUAL:
            self.assertTrue(s["title"] and s["group"] and s["body"], s["id"])
            for kind, val in s["body"]:
                self.assertIn(kind, KINDS, s["id"])
                if kind == "table":
                    self.assertTrue(all(len(r) == len(val[0]) for r in val), s["id"])
        self.assertGreaterEqual(len(H.FAQ), 15)

    def test_pages_exist_in_app(self):
        src = open(os.path.join(ROOT, "ui", "app.py"), encoding="utf-8").read()
        shell_pages = set(re.findall(r"self\.(\w+) = (?:self\.add_page|model_frame)", src))
        for s in H.MANUAL:
            if s["page"]:
                self.assertIn(s["page"], shell_pages, f"{s['id']}: {s['page']} is not a sidebar page")
        for p in ("tab_load_data", "tab_preprocessing", "tab_validation", "tab_predict", "tab_assistant"):
            self.assertIsNotNone(H.page_section(p))

    def test_search(self):
        hits = H.search("sample id")
        self.assertTrue(any(h[1] == "faq" for h in hits))
        self.assertTrue(any(h[2] == "load" for h in hits))
        self.assertEqual(H.search(""), [])
        self.assertEqual(H.search("zzqqxx"), [])
        self.assertIn("validate", [h[2] for h in H.search("protocol lock")[:2]])

    def test_markdown_and_pdf(self):
        md = H.markdown()
        for s in H.MANUAL:
            self.assertIn(s["title"], md)
        d = tempfile.mkdtemp()
        path = H.build_pdf(os.path.join(d, "manual.pdf"))
        with open(path, "rb") as f:
            head = f.read(5)
        self.assertEqual(head, b"%PDF-")
        self.assertGreater(os.path.getsize(path), 20000)

    def test_legal_texts(self):
        from auth.agreement import load_eula
        eula = load_eula()
        self.assertIn("END USER LICENCE AGREEMENT", eula)
        lic = open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read()
        self.assertIn("NOT OPEN-SOURCE", lic)
        notice = open(os.path.join(ROOT, "NOTICE"), encoding="utf-8").read()
        self.assertNotIn("GNU General Public License", notice)   # no GPL code may be bundled


if __name__ == "__main__":
    unittest.main()
