"""Saved prediction tests:  python -m unittest discover tests"""
import csv
import io
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import saved_predictions as sp  # noqa: E402


class SavedPredictionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / "predictions.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_then_load_newest_first(self):
        sp.add(self.path, {"ph": 6.5, "temp": -3.0}, .12, .3, "2026-10-24_101010", "first")
        sp.add(self.path, {"ph": 8.0, "temp": 20.0}, .55, .3, "2026-10-24_101010", "second", "California")
        recs = sp.load(self.path)
        self.assertEqual([r["note"] for r in recs], ["second", "first"])
        self.assertEqual(recs[0]["source"], "California")
        self.assertTrue(recs[0]["above_cutoff"])
        self.assertFalse(recs[1]["above_cutoff"])
        self.assertEqual(recs[1]["values"], {"ph": 6.5, "temp": -3.0})

    def test_missing_file_is_empty(self):
        self.assertEqual(sp.load(self.path), [])

    def test_broken_lines_are_skipped(self):
        sp.add(self.path, {"ph": 7.0}, .2, .3, None)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write("half a line {\n[1, 2]\n\n")
        sp.add(self.path, {"ph": 7.5}, .4, .3, None)
        self.assertEqual([r["values"]["ph"] for r in sp.load(self.path)], [7.5, 7.0])

    def test_csv_columns_and_formula_escaping(self):
        sp.add(self.path, {"ph": 6.5, "temp": -3.0}, .12, .3, "r1", "=HYPERLINK(\"x\")", "-Coast")
        sp.add(self.path, {"ph": 8.0, "temp": 20.0}, .55, None, "r1", "plain, with comma")
        rows = list(csv.reader(io.StringIO(sp.to_csv(sp.load(self.path)))))
        self.assertEqual(rows[0], sp._FIXED + ["ph", "temp"])
        self.assertEqual(rows[1][1], "plain, with comma")
        self.assertEqual(rows[1][6], "")  # no cutoff, so no verdict
        self.assertEqual(rows[2][1], "'=HYPERLINK(\"x\")")
        self.assertEqual(rows[2][2], "'-Coast")
        self.assertEqual(rows[2][-1], "-3.0")  # negative numbers stay numbers

    def test_chance_is_kept(self):
        sp.add(self.path, {"ph": 7.0}, .2, .3, None, chance=.15)
        sp.add(self.path, {"ph": 7.0}, .2, .3, None)
        recs = sp.load(self.path)
        self.assertIsNone(recs[0]["chance"])
        self.assertEqual(recs[1]["chance"], .15)

    def test_hide_keeps_the_data_but_drops_it_from_lists(self):
        sp.add(self.path, {"ph": 6.0}, .1, .3, None, "keep")
        sp.add(self.path, {"ph": 7.0}, .2, .3, None, "hide me")
        line = [r for r in sp.load(self.path) if r["note"] == "hide me"][0]["line"]
        sp.hide(self.path, line)
        self.assertEqual([r["note"] for r in sp.load(self.path)], ["keep"])
        self.assertIn("hide me", self.path.read_text(encoding="utf-8"))  # nothing is deleted
        self.assertEqual(len(list(csv.reader(io.StringIO(sp.to_csv(sp.load(self.path)))))), 2)

    def test_hide_rejects_unknown_lines(self):
        sp.add(self.path, {"ph": 6.0}, .1, .3, None)
        for bad in (0, 2, 99, -1, "1", True, None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                sp.hide(self.path, bad)

    def test_text_checks(self):
        self.assertEqual(sp.text(None, "note", 5), "")
        self.assertEqual(sp.text("  hi  ", "note", 5), "hi")
        for bad in [123, ["a"], "x" * 6]:
            with self.assertRaises(ValueError):
                sp.text(bad, "note", 5)


if __name__ == "__main__":
    unittest.main()
