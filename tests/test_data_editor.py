"""Data editor model: edits, validation, paste, exclusions, sets, sorting, find, undo/redo, active data."""

import unittest

import numpy as np
import pandas as pd

from core import data_editor as de


def make(n=6, p=5, sid=True):
    rng = np.random.default_rng(0)
    ids = [f"S{i // 2 + 1}" for i in range(n)]               # replicate pairs: S1, S1, S2, S2, ...
    frame = pd.DataFrame({"SampleID": ids, "Moisture": np.arange(n, dtype=float) + 10,
                          "Batch": list("BABABA")[:n]})
    wl = np.linspace(1000, 1400, p)
    for j, w in enumerate(wl):
        frame[f"{w:g}"] = rng.normal(size=n)
    ds = de.from_load_settings(frame, 2, 2, 4, 3 + p, sid_col=1 if sid else 0, wavelengths=wl)
    return frame, ds


class TestParsing(unittest.TestCase):
    def test_parse_number(self):
        self.assertEqual(de.parse_number("1,25"), 1.25)
        self.assertEqual(de.parse_number(" -3.5e2 "), -350.0)
        self.assertEqual(de.parse_number(4), 4.0)
        for bad in ("", "abc", "1,234,5", None, float("nan"), "inf", True):
            self.assertIsNone(de.parse_number(bad), bad)

    def test_parse_block_and_tsv(self):
        self.assertEqual(de.parse_block("1\t2\r\n3\t4\r\n"), [["1", "2"], ["3", "4"]])
        self.assertEqual(de.parse_block("a\nb"), [["a"], ["b"]])
        self.assertEqual(de.parse_block(de.to_tsv([[1.5, "x"], [None, 2]])), [["1.5", "x"], ["", "2"]])


class TestEditing(unittest.TestCase):
    def test_roles(self):
        _, ds = make()
        self.assertEqual(ds.roles[:4], [de.ROLE_ID, de.ROLE_REF, de.ROLE_META, de.ROLE_SPEC])
        self.assertEqual(len(ds.spec_cols), 5)
        self.assertEqual(ds.wavelengths[0], 1000)

    def test_numeric_validation(self):
        _, ds = make()
        changed, refused = ds.set_cells([(0, 3, "0,5"), (1, 3, "abc"), (2, 1, ""), (0, 2, "anything"), (0, 0, " ")])
        self.assertEqual(changed, 2)                         # the spectral cell and the free-text metadata cell
        self.assertEqual({(r, c) for r, c, _ in refused}, {(1, 3), (2, 1), (0, 0)})
        self.assertEqual(ds.value(0, 3), 0.5)
        self.assertEqual(ds.value(0, 2), "anything")

    def test_paste_block_clipped(self):
        _, ds = make()
        text = "1\t2\t3\n4\tx\t6\n7\t8\t9\n"
        changed, refused, clipped = ds.paste(4, 5, text)     # rows 4..6 (6 does not exist), cols 5..7
        self.assertEqual(clipped, 3)
        self.assertEqual(len(refused), 1)
        self.assertEqual(changed, 5)
        self.assertEqual(ds.value(4, 5), 1.0)
        self.assertEqual(ds.value(5, 7), 6.0)
        self.assertEqual(ds.undo_label(), "Paste")
        ds.undo()
        self.assertNotEqual(ds.value(4, 5), 1.0)

    def test_copy_text(self):
        _, ds = make()
        txt = ds.copy_text([0, 1], [0, 1], header=True)
        self.assertEqual(txt.split("\n")[0], "SampleID\tMoisture")
        self.assertEqual(de.parse_block(txt)[2], ["S1", "11.0"])


class TestExclusions(unittest.TestCase):
    def test_rows_and_columns(self):
        _, ds = make()
        ds.set_rows_excluded([0, 1])
        ds.set_cols_excluded([3, 4])
        a = ds.active()
        self.assertEqual(a["X"].shape, (4, 3))
        self.assertEqual(a["keys"], [2, 3, 4, 5])
        self.assertEqual(list(a["ids"]), ["S2", "S2", "S3", "S3"])
        self.assertEqual(a["spec_index"], [2, 3, 4])
        self.assertEqual(len(a["frame"]), 4)
        self.assertEqual(a["frame"].shape[1], ds.n_cols)        # excluded columns stay in the frame
        Xe, wl = ds.excluded_spectra()
        self.assertEqual(Xe.shape, (2, 3))
        ds.set_rows_excluded([0], excluded=False)
        self.assertEqual(ds.active()["keys"], [0, 2, 3, 4, 5])

    def test_guards(self):
        _, ds = make()
        with self.assertRaises(de.EditError):
            ds.set_rows_excluded(range(ds.n_rows))
        with self.assertRaises(de.EditError):
            ds.set_cols_excluded([1])                           # the only reference column
        with self.assertRaises(de.EditError):
            ds.set_cols_excluded(ds.spec_cols)
        with self.assertRaises(de.EditError):
            ds.set_cols_excluded([0])                           # sample ID
        self.assertFalse(ds.can_undo())

    def test_range(self):
        _, ds = make()
        self.assertEqual(ds.spec_cols_in_range(1250, 1050), [4, 5])


class TestSets(unittest.TestCase):
    def test_sample_sets_follow_sorting(self):
        _, ds = make()
        ds.add_sample_set("test", [0, 1])
        ds.sort_by(1, ascending=False)
        self.assertEqual(ds.key_at(0), 5)
        self.assertEqual(ds.set_positions("sample", "test"), [4, 5])
        a = ds.active()
        self.assertEqual(list(ds.set_mask("test", a["keys"])), [False] * 4 + [True] * 2)

    def test_variable_set_in_use(self):
        _, ds = make()
        ds.add_variable_set("region", ds.spec_cols_in_range(1000, 1200) + [0, 1])   # non-spectral columns dropped
        self.assertEqual(ds.variable_sets["region"], {3, 4, 5})
        ds.use_variable_set("region")
        self.assertEqual(ds.active()["X"].shape[1], 3)
        ds.set_cols_excluded([3])
        self.assertEqual(ds.active()["spec_index"], [1, 2])
        ds.delete_set("variable", "region")
        self.assertIsNone(ds.variable_set_in_use)
        self.assertEqual(ds.active()["X"].shape[1], 4)
        with self.assertRaises(de.EditError):
            ds.use_variable_set("nope")
        with self.assertRaises(de.EditError):
            ds.add_sample_set(" ", [0])


class TestSortFind(unittest.TestCase):
    def test_sort_text_and_empty(self):
        frame, _ = make()
        frame.loc[2, "Batch"] = None
        ds = de.from_load_settings(frame, 2, 2, 4, 8, sid_col=1)
        ds.sort_by(2)
        self.assertEqual([ds.value(k, 2) for k in ds.order], ["A", "A", "A", "B", "B", None])

    def test_find_wraps(self):
        _, ds = make()
        self.assertEqual(ds.find("s2"), (2, 0))
        self.assertEqual(ds.find("s2", start=(2, 0)), (3, 0))
        self.assertEqual(ds.find("s2", start=(3, 0)), (2, 0))
        self.assertIsNone(ds.find("zzz"))
        self.assertIsNone(ds.find(""))


class TestUndo(unittest.TestCase):
    def test_undo_redo_all_kinds(self):
        _, ds = make()
        orig = ds.value(0, 3)
        ds.set_cells([(0, 3, 9.0)])
        ds.set_rows_excluded([1])
        ds.add_sample_set("cal", [2, 3])
        ds.sort_by(1, ascending=False)
        self.assertEqual(ds.undo(), "Sort by Moisture descending")
        self.assertEqual(ds.order, list(range(6)))
        ds.undo()
        self.assertEqual(ds.sample_sets, {})
        ds.undo()
        self.assertEqual(ds.row_excluded, set())
        ds.undo()
        self.assertEqual(ds.value(0, 3), orig)
        self.assertFalse(ds.can_undo())
        for _ in range(4):
            ds.redo()
        self.assertEqual(ds.value(0, 3), 9.0)
        self.assertEqual(ds.row_excluded, {1})
        self.assertEqual(ds.sample_sets, {"cal": {2, 3}})
        self.assertEqual(ds.key_at(0), 5)
        ds.undo()
        ds.set_cells([(0, 3, 1.0)])                             # a new change clears redo
        self.assertFalse(ds.can_redo())

    def test_no_op_is_not_a_step(self):
        _, ds = make()
        ds.set_cells([(0, 3, ds.value(0, 3))])
        ds.set_rows_excluded([])
        self.assertFalse(ds.can_undo())

    def test_edit_after_sort_hits_right_row(self):
        _, ds = make()
        ds.sort_by(1, ascending=False)                          # display row 0 is key 5
        ds.set_cells([(0, 1, 99)])
        self.assertEqual(ds.value(5, 1), 99.0)
        ds.undo()
        ds.undo()
        self.assertEqual(ds.value(5, 1), 15.0)


class TestFromLoad(unittest.TestCase):
    def test_overlap_and_id_inside_data(self):
        frame, _ = make()
        with self.assertRaises(de.EditError):
            de.from_load_settings(frame, 2, 4, 4, 8)
        ds = de.from_load_settings(frame, 2, 2, 4, 8, sid_col=2)   # ID column set to the reference column
        self.assertIsNone(ds.id_col)
        self.assertEqual(ds.label(0), "row 1")
        ds2 = de.from_load_settings(frame, 2, 2, 4, 8, wavelengths=[1, 2])   # wrong length: numbered
        self.assertEqual(list(ds2.wavelengths), [1, 2, 3, 4, 5])


if __name__ == "__main__":
    unittest.main()


def make_two_refs(n=6, p=4):
    """SampleID, Protein, Dry matter (references), Batch, Temp (metadata), then spectra."""
    rng = np.random.default_rng(1)
    frame = pd.DataFrame({"SampleID": [f"S{i + 1}" for i in range(n)],
                          "Protein": np.arange(n, dtype=float) + 10, "Dry matter": np.full(n, 80.0),
                          "Batch": list("ABABAB")[:n], "Temp": ["20", "21,5", "", "x", "23", "24"][:n]})
    wl = np.linspace(1000, 1300, p)
    for w in wl:
        frame[f"{w:g}"] = rng.normal(size=n)
    return frame, de.from_load_settings(frame, 2, 3, 6, 5 + p, sid_col=1, wavelengths=wl)


class TestFormulas(unittest.TestCase):
    def setUp(self):
        self.frame, self.ds = make_two_refs()

    def test_arithmetic_functions_and_numbers(self):
        cols, allowed = self.ds.columns, self.ds.formula_inputs()
        get = self.ds._column_values
        f = de.parse_formula("[Protein] / [dry matter] * 100", cols, allowed)
        np.testing.assert_allclose(f.evaluate(get, 6), (np.arange(6) + 10) / 80 * 100)
        f = de.parse_formula("log10([#2]) + 2^2 - -1", cols, allowed)
        np.testing.assert_allclose(f.evaluate(get, 6), np.log10(np.arange(6) + 10) + 5)
        f = de.parse_formula("max([Temp], 22) ", cols, allowed)     # text metadata read as numbers, else empty
        np.testing.assert_allclose(f.evaluate(get, 6), [22, 22, np.nan, np.nan, 23, 24])

    def test_bad_results_are_empty(self):
        f = de.parse_formula("log([Protein] - 12) + 1 / ([Protein] - 11)", self.ds.columns, self.ds.formula_inputs())
        v = f.evaluate(self.ds._column_values, 6)
        self.assertTrue(np.isnan(v[:3]).all())                       # log of <= 0, and division by zero
        self.assertTrue(np.isfinite(v[3:]).all())

    def test_refused(self):
        cols, allowed = self.ds.columns, self.ds.formula_inputs()
        for text in ("", "[Protein", "[Nope] * 2", "[1000] * 2", "[SampleID]", "Protein * 2", "3 * 4",
                     "__import__('os')", "[Protein].real", "open([Protein])", "[Protein] if 1 else 2",
                     "[Protein] < 3", "log", "log([Protein], 2)", "[#99]", "'a'", "[Protein] @ 2"):
            with self.assertRaises(de.EditError, msg=text):
                de.parse_formula(text, cols, allowed)


class TestComputedColumns(unittest.TestCase):
    def setUp(self):
        self.frame, self.ds = make_two_refs()

    def test_added_after_loaded_columns_and_modelled(self):
        ds = self.ds
        n0 = ds.n_cols
        c = ds.add_computed_column("Protein DM", "[Protein] / [Dry matter] * 100")
        self.assertEqual(c, n0)
        self.assertEqual(ds.roles[c], de.ROLE_REF)
        self.assertTrue(ds.is_computed(c) and not ds.is_computed(1))
        a = ds.active()
        self.assertEqual(a["ref_names"], ["Protein", "Dry matter", "Protein DM"])
        np.testing.assert_allclose(a["y"][:, 2], (np.arange(6) + 10) / 0.8)
        self.assertEqual(list(a["frame"].columns[:n0]), list(self.frame.columns))   # loaded positions unchanged
        self.assertIn("1 computed column", ds.summary())

    def test_cells_are_read_only_and_follow_their_inputs(self):
        ds = self.ds
        c = ds.add_computed_column("P2", "[Protein] * 2")
        changed, refused = ds.set_cells([(0, c, "5"), (0, 1, "50")])
        self.assertEqual((changed, len(refused)), (1, 1))
        self.assertEqual(ds.value(0, c), 100.0)
        changed, refused, _ = ds.paste(0, c - 1, "1\t2")             # the computed cell of the block is refused
        self.assertEqual(len(refused), 1)
        ds.undo()
        ds.undo()
        self.assertEqual(ds.value(0, c), 20.0)
        ds.redo()
        self.assertEqual(ds.value(0, c), 100.0)

    def test_chained_edit_remove_and_undo(self):
        ds = self.ds
        a = ds.add_computed_column("A", "[Protein] + 1")
        b = ds.add_computed_column("B", "[A] * 2")
        self.assertEqual(ds.value(0, b), 22.0)
        with self.assertRaises(de.EditError):
            ds.remove_computed_column(a)                              # B uses it
        with self.assertRaises(de.EditError):
            ds.edit_computed_column(a, "A", "[B] + 1")                # may only read columns to its left
        with self.assertRaises(de.EditError):
            ds.edit_computed_column(a, "A renamed", "[Protein] + 1")  # B refers to it by name
        with self.assertRaises(de.EditError):
            ds.add_computed_column("protein", "[Protein]")            # name taken (case ignored)
        with self.assertRaises(de.EditError):
            ds.remove_computed_column(1)                              # loaded columns are excluded, not removed
        ds.edit_computed_column(a, "A", "[Protein] + 2")
        self.assertEqual(ds.value(0, b), 24.0)
        ds.set_cols_excluded([b])
        ds.remove_computed_column(b)
        self.assertEqual(ds.n_cols, a + 1)
        self.assertNotIn(b, ds.col_excluded)
        ds.remove_computed_column(a)
        self.assertEqual(ds.computed, [])
        for _ in range(4):
            ds.undo()                                                # remove A, remove B, exclude B, edit A
        self.assertEqual([x["name"] for x in ds.computed], ["A", "B"])
        self.assertEqual(ds.value(0, b), 22.0)
        self.assertNotIn(b, ds.col_excluded)
        ds.redo()
        ds.redo()
        self.assertIn(b, ds.col_excluded)

    def test_removing_shifts_later_exclusions(self):
        ds = self.ds
        a = ds.add_computed_column("A", "[Protein] + 1")
        b = ds.add_computed_column("B", "[Dry matter] + 1")
        ds.set_cols_excluded([b])
        ds.remove_computed_column(a)
        self.assertEqual(ds.columns[a], "B")
        self.assertEqual(ds.col_excluded, {a})

    def test_replace_a_reference_with_a_computed_one(self):
        ds = self.ds
        c = ds.add_computed_column("Protein DM", "[Protein] / [Dry matter] * 100")
        ds.set_cols_excluded([1, 2])
        self.assertEqual(ds.active()["ref_names"], ["Protein DM"])
        with self.assertRaises(de.EditError):
            ds.set_cols_excluded([c])                                 # the last included reference
        with self.assertRaises(de.EditError):
            ds.remove_computed_column(c)

    def test_preview_sort_and_find(self):
        ds = self.ds
        vals, empty = ds.preview_formula("100 / ([Protein] - 10)")
        self.assertEqual(empty, 1)
        c = ds.add_computed_column("Inv", "100 / ([Protein] - 10)")
        ds.sort_by(c, ascending=True)
        self.assertEqual(ds.order[-1], 0)                              # its empty cell sorts last
        self.assertEqual(ds.find("33.3")[1], c)
