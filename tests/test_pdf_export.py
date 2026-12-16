"""PDF export tests:  python -m unittest discover tests"""
import csv
import http.client
import io
import json
import pathlib
import re
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import pdf_export  # noqa: E402
import runs  # noqa: E402
import saved_predictions as sp  # noqa: E402
import serve  # noqa: E402

try:
    import reportlab  # noqa: F401
    HAVE = True
except ImportError:
    HAVE = False


def pages(pdf):
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf))


def words(pdf):
    """Text drawn in an uncompressed PDF, with line breaks and escapes undone."""
    found = re.findall(rb"\(((?:\\.|[^\\()])*)\) Tj", pdf)
    text = " ".join(t.decode("latin-1") for t in found)
    text = re.sub(r"\\(\d{3})", lambda m: chr(int(m.group(1), 8)), text)
    return " ".join(re.sub(r"\\(.)", r"\1", text).split())


def fake_run(i, note=""):
    return {"id": f"2026-10-{i:02d}_090000", "note": note,
            "meta": {"trees": 100, "spatial_auc": .7279, "features": ["pet", "twi"], "created": "2026-10-02 09:00:00"},
            "metrics": [["ROC-AUC", .85, .73]], "importance": [["pet", .2], ["twi", .3]]}


@unittest.skipUnless(HAVE, "reportlab not installed")
class BuildTest(unittest.TestCase):
    def test_runs_pdf_holds_every_column_and_row_of_the_csv(self):
        head, rows = runs.table([fake_run(2, "leaf 30"), fake_run(1)])
        text = words(pdf_export.runs_pdf(head, rows, compress=False))
        for name in head[1:]:
            self.assertIn(name.replace("_", " "), text, name)
        for want in ("Run history", "2 saved runs", "2026-10-02_090000", "2026-10-01_090000", "leaf 30", "0.7279",
                     "pet twi", "Page 1 of"):
            self.assertIn(want, text)

    def test_long_tables_go_on_over_numbered_pages_with_the_header_repeated(self):
        rows = [[f"item {i}", "a", "b", "c"] for i in range(200)]
        pdf = pdf_export.compare_pdf("A", "B", rows, compress=False)
        n = pages(pdf)
        text = words(pdf)
        self.assertGreater(n, 2)
        self.assertIn(f"Page {n} of {n}", text)
        self.assertEqual(text.count("Run A (A)"), n)
        self.assertIn("item 199", text)

    def test_wide_tables_are_landscape_and_small_ones_portrait(self):
        def size(pdf):
            w, h = re.search(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)", pdf).groups()
            return float(w), float(h)
        w, h = size(pdf_export.runs_pdf(*runs.table([fake_run(1)]), compress=False))
        self.assertGreater(w, h)
        w, h = size(pdf_export.build("T", "", [(None, ["a", "b"], [["1", "2"]])], compress=False))
        self.assertLess(w, h)

    def test_empty_exports_still_make_a_page(self):
        self.assertIn("Nothing to show yet", words(pdf_export.runs_pdf(*runs.table([]), compress=False)))
        self.assertIn("Nothing to show yet", words(pdf_export.predictions_pdf(*sp.table([]), sp.FIXED, compress=False)))

    def test_notes_are_text_not_markup_or_formulas(self):
        rec = {"saved_at": "2026-10-02 09:00:00", "note": "=1+1 <b>&amp; Łódź 漢 µ", "source": "x" * 120,
               "run_id": "r", "score": .5, "cutoff": .4, "above_cutoff": True, "chance": None, "values": {"pet": 1.5}}
        text = words(pdf_export.predictions_pdf(*sp.table([rec]), sp.FIXED, compress=False))
        self.assertIn("=1+1<b>&amp;", text.replace(" ", ""))  # no apostrophe guard: a PDF runs no formulas
        self.assertIn("dz ? ", text)
        self.assertIn("yes", text)
        self.assertIn("pet", text)

    def test_compare_rejects_bad_rows(self):
        for bad in (None, [], ["x"], [["a", "b", "c"]], [["a", "b", "c", 4]], [["a"] * 4] * 301, [["x" * 2001] + ["b"] * 3]):
            with self.assertRaises(ValueError, msg=repr(bad)[:60]):
                pdf_export.compare_pdf("A", "B", bad)


class RoutesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        (d / "results.json").write_text(json.dumps({"meta": {"trees": 100}, "metrics": [["ROC-AUC", .8, .7]],
                                                    "importance": [["pet", .2]]}), encoding="utf-8")
        (d / "report.html").write_text("x", encoding="utf-8")
        self.old = serve.RUNS, serve.PREDS
        serve.RUNS, serve.PREDS = d / "runs", d / "predictions.jsonl"
        self.a = runs.archive(serve.RUNS, d / "results.json", d / "report.html", t=100000).name
        self.b = runs.archive(serve.RUNS, d / "results.json", d / "report.html", t=200000).name
        runs.set_note(serve.RUNS, self.a, "=cmd()")
        sp.add(serve.PREDS, {"pet": 1.0}, .5, .4, self.a, "@note", "-Coast")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), serve.H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        serve.RUNS, serve.PREDS = self.old
        self.tmp.cleanup()

    def ask(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=30)
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, dict(r.getheaders()), data

    def compare(self, **body):
        return self.ask("POST", "/compare.pdf", json.dumps(body), {"X-Requested-With": "report"})

    @unittest.skipUnless(HAVE, "reportlab not installed")
    def test_pdf_routes_send_a_named_pdf(self):
        rows = [["Settings", "", "", ""], ["Trees", "100", "100", ""]]
        for (code, head, data), name in ((self.ask("GET", "/runs.pdf"), "run_history.pdf"),
                                         (self.ask("GET", "/predictions.pdf"), "saved_predictions.pdf"),
                                         (self.compare(a=self.a, b=self.b, rows=rows), "run_comparison.pdf")):
            self.assertEqual(code, 200, name)
            self.assertEqual(head["Content-Type"], "application/pdf")
            self.assertIn(name, head["Content-Disposition"])
            self.assertTrue(data.startswith(b"%PDF-"))

    def test_compare_refuses_bad_input_and_other_sites(self):
        rows = [["Trees", "1", "2", ""]]
        self.assertEqual(self.compare(a="../x", b=self.b, rows=rows)[0], 400)
        self.assertEqual(self.compare(a=self.a, b=self.b, rows="x")[0], 400)
        self.assertEqual(self.ask("POST", "/compare.pdf", "{", {"X-Requested-With": "report"})[0], 400)
        self.assertEqual(self.ask("POST", "/compare.pdf", "{}")[0], 403)
        self.assertEqual(self.ask("GET", "/runs.pdf", headers={"Host": "evil.com"})[0], 403)

    def test_missing_reportlab_is_explained(self):
        old = {k: v for k, v in sys.modules.items() if k.split(".")[0] == "reportlab"}
        for k in old:
            del sys.modules[k]
        sys.modules["reportlab"] = None  # makes "import reportlab" fail
        try:
            code, _, data = self.ask("GET", "/runs.pdf")
        finally:
            del sys.modules["reportlab"]
            sys.modules.update(old)
        self.assertEqual(code, 503)
        self.assertIn("pip install", json.loads(data)["error"])

    def test_spreadsheets_keep_the_formula_guard(self):
        for path, want in (("/runs.csv", "'=cmd()"), ("/predictions.csv", "'@note")):
            rows = list(csv.reader(io.StringIO(self.ask("GET", path)[2].decode("utf-8-sig"))))
            self.assertIn(want, [c for r in rows for c in r])


if __name__ == "__main__":
    unittest.main()
