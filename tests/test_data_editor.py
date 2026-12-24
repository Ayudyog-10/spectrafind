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
