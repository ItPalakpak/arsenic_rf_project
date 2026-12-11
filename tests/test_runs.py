"""Run history tests. Standard library only:  python -m unittest discover tests"""
import json
import pathlib
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import runs  # noqa: E402


class RunHistoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()  # every file lives here and is removed afterwards
        self.dir = pathlib.Path(self.tmp.name)
        self.root = self.dir / "runs"
        self.results = self.dir / "results.json"
        self.report = self.dir / "report.html"
        self.results.write_text(json.dumps({"meta": {"trees": 10}, "metrics": [["ROC-AUC", .8, .7]],
                                            "importance": [["pet", .2]]}), encoding="utf-8")
        self.report.write_text("<html></html>", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_archive_then_list_newest_first(self):
        runs.archive(self.root, self.results, self.report, t=time.mktime((2026, 10, 1, 9, 0, 0, 0, 0, -1)))
        runs.archive(self.root, self.results, self.report, t=time.mktime((2026, 10, 2, 9, 0, 0, 0, 0, -1)))
        listed = runs.list_runs(self.root)
        self.assertEqual([r["id"] for r in listed], ["2026-10-02_090000", "2026-10-01_090000"])
        self.assertEqual(listed[0]["meta"], {"trees": 10})
        self.assertEqual(listed[0]["metrics"], [["ROC-AUC", .8, .7]])
        self.assertTrue((self.root / "2026-10-02_090000" / "report.html").is_file())

    def test_list_skips_foreign_and_broken_folders(self):
        (self.root / "notes").mkdir(parents=True)
        (self.root / "notes" / "results.json").write_text("{}", encoding="utf-8")
        (self.root / "2026-10-03_090000").mkdir()
        (self.root / "2026-10-03_090000" / "results.json").write_text("not json", encoding="utf-8")
        self.assertEqual(runs.list_runs(self.root), [])

    def test_list_without_folder_is_empty(self):
        self.assertEqual(runs.list_runs(self.root), [])

    def test_run_page_rejects_bad_ids(self):
        d = runs.archive(self.root, self.results, self.report)
        self.assertEqual(runs.run_page(self.root, d.name), d / "report.html")
        for bad in ["../results", "..", "", None, d.name + "/../..", "2026-10-02_09000", "2099-01-01_000000"]:
            self.assertIsNone(runs.run_page(self.root, bad), bad)

    def test_same_second_fails_loudly(self):
        runs.archive(self.root, self.results, self.report, t=1)
        with self.assertRaises(FileExistsError):
            runs.archive(self.root, self.results, self.report, t=1)

    def test_seed_only_once_and_only_with_files(self):
        self.assertIsNone(runs.seed(self.root, self.dir / "missing.json", self.report))
        first = runs.seed(self.root, self.results, self.report)
        self.assertIsNotNone(first)
        self.assertIsNone(runs.seed(self.root, self.results, self.report))
        self.assertEqual(len(runs.list_runs(self.root)), 1)


class RunNoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.root = self.dir / "runs"
        (self.dir / "results.json").write_text('{"meta": {}}', encoding="utf-8")
        (self.dir / "report.html").write_text("x", encoding="utf-8")
        self.rid = runs.archive(self.root, self.dir / "results.json", self.dir / "report.html", t=1).name

    def tearDown(self):
        self.tmp.cleanup()

    def test_note_is_saved_and_listed(self):
        self.assertEqual(runs.list_runs(self.root)[0]["note"], "")
        runs.set_note(self.root, self.rid, "  leaf 30, first try  ")
        self.assertEqual(runs.list_runs(self.root)[0]["note"], "leaf 30, first try")
        runs.set_note(self.root, self.rid, "")
        self.assertEqual(runs.list_runs(self.root)[0]["note"], "")

    def test_bad_ids_and_long_notes_are_refused(self):
        for bad in ["../x", "2099-01-01_000000", ""]:
            with self.assertRaises(ValueError, msg=bad):
                runs.set_note(self.root, bad, "x")
        with self.assertRaises(ValueError):
            runs.set_note(self.root, self.rid, "x" * (runs.NOTE_MAX + 1))
        with self.assertRaises(ValueError):
            runs.set_note(self.root, self.rid, 5)


class PromoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.names = ["results.json", "model.joblib"]
        for n in self.names:
            (self.dir / n).write_text("old", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_swaps_all_new_files_in(self):
        for n in self.names:
            (self.dir / runs.staged(n)).write_text("new", encoding="utf-8")
        runs.promote(self.dir, self.names)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), sorted(self.names))
        self.assertTrue(all((self.dir / n).read_text(encoding="utf-8") == "new" for n in self.names))

    def test_missing_new_file_changes_nothing(self):
        (self.dir / runs.staged("results.json")).write_text("new", encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            runs.promote(self.dir, self.names)
        self.assertTrue(all((self.dir / n).read_text(encoding="utf-8") == "old" for n in self.names))

    def test_staged_name_keeps_the_extension(self):
        self.assertEqual(runs.staged("report.html"), "report.new.html")
        self.assertEqual(pathlib.Path(runs.staged("outputs/results.json")), pathlib.Path("outputs/results.new.json"))

    def test_csv_export_one_row_per_run(self):
        import csv as _csv
        listed = [{"id": "2026-10-02_090000", "note": "=leaf 30", "meta": {"trees": 100, "spatial_auc": .73,
                   "features": ["pet", "twi"]}, "metrics": [["ROC-AUC", .85, .73]], "importance": [["pet", .2]]},
                  {"id": "2026-10-01_090000", "note": "", "meta": {"trees": 50}, "metrics": [],
                   "importance": [["twi", .3]]}]
        rows = list(_csv.reader(runs.to_csv(listed).splitlines()))
        head = rows[0]
        self.assertEqual(len(rows), 3)
        r1 = dict(zip(head, rows[1]))
        self.assertEqual(r1["note"], "'=leaf 30")                 # formula guard
        self.assertEqual(r1["trees"], "100")
        self.assertEqual(r1["roc_auc_regions"], "0.73")
        self.assertEqual(r1["roc_auc_random_rows"], "0.85")
        self.assertEqual(r1["clues"], "pet twi")
        self.assertEqual(dict(zip(head, rows[2]))["importance_twi"], "0.3")


if __name__ == "__main__":
    unittest.main()
