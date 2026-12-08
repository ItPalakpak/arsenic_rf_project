"""Asset inlining tests:  python -m unittest discover tests"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import inline  # noqa: E402


class InlineAssetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "assets" / "js").mkdir(parents=True)
        (self.root / "assets" / "a.css").write_text("body{color:red}\n", encoding="utf-8")
        (self.root / "assets" / "js" / "a.js").write_text("var x='\\1 $1';\n", encoding="utf-8")
        (self.root / "assets" / "favicon.svg").write_text("<svg/>", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_links_become_inline_blocks_in_place(self):
        html = ('<head><link rel="stylesheet" href="assets/a.css"></head>'
                '<body><script>var DATA=1;</script><script src="assets/js/a.js"></script></body>')
        out = inline.inline_assets(html, self.root)
        self.assertEqual(out, "<head><style>\nbody{color:red}\n</style></head>"
                              "<body><script>var DATA=1;</script><script>\nvar x='\\1 $1';\n</script></body>")

    def test_other_links_are_left_alone(self):
        html = '<link rel="stylesheet" href="https://fonts.googleapis.com/x.css"><script src="cdn.js"></script>'
        self.assertEqual(inline.inline_assets(html, self.root), html)

    def test_missing_file_fails_loudly(self):
        with self.assertRaises(FileNotFoundError):
            inline.inline_assets('<script src="assets/js/nope.js"></script>', self.root)

    def test_closing_script_tag_in_code_is_refused(self):
        (self.root / "assets" / "js" / "bad.js").write_text("s='</script>';", encoding="utf-8")
        with self.assertRaises(ValueError):
            inline.inline_assets('<script src="assets/js/bad.js"></script>', self.root)

    def test_paths_outside_assets_are_refused(self):
        (self.root / "secret.js").write_text("x", encoding="utf-8")
        with self.assertRaises(ValueError):
            inline.inline_assets('<script src="assets/../secret.js"></script>', self.root)

    def test_asset_path_serves_css_and_js_and_blocks_traversal(self):
        self.assertEqual(inline.asset_path(self.root, "/assets/a.css"),
                         ((self.root / "assets" / "a.css").resolve(), "text/css"))
        self.assertEqual(inline.asset_path(self.root, "/assets/js/a.js?v=1"),
                         ((self.root / "assets" / "js" / "a.js").resolve(), "application/javascript"))
        self.assertEqual(inline.asset_path(self.root, "/assets/favicon.svg"),
                         ((self.root / "assets" / "favicon.svg").resolve(), "image/svg+xml"))
        inlined = inline.inline_assets('<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">', self.root)
        self.assertIn("data:image/svg+xml;base64,", inlined)
        (self.root / "secret.js").write_text("x", encoding="utf-8")
        (self.root / "assets" / "note.txt").write_text("x", encoding="utf-8")
        for bad in ("/assets/../secret.js", "/assets/nope.js", "/assets/note.txt", "/assets/", "/other/a.css"):
            self.assertIsNone(inline.asset_path(self.root, bad), bad)


class PageIsStaleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "assets" / "js").mkdir(parents=True)
        self.tpl = self.root / "report_template.html"
        self.css = self.root / "assets" / "report.css"
        self.js = self.root / "assets" / "js" / "core.js"
        self.page = self.root / "report.html"
        for f in (self.tpl, self.css, self.js, self.page):
            f.write_text("x", encoding="utf-8")
        self.at(1000, self.tpl, self.css, self.js)
        self.at(2000, self.page)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def at(t, *files):
        for f in files:
            os.utime(f, (t, t))

    def test_page_newer_than_everything_is_fresh(self):
        self.assertFalse(inline.page_is_stale(self.page, self.root))

    def test_newer_template_or_asset_makes_it_stale(self):
        for f in (self.tpl, self.css, self.js):
            self.at(3000, f)
            self.assertTrue(inline.page_is_stale(self.page, self.root), f.name)
            self.at(1000, f)

    def test_newer_flowchart_makes_it_stale(self):
        fc = self.root / "Documentations" / "flowchart.py"
        fc.parent.mkdir()
        fc.write_text("x", encoding="utf-8")
        self.at(1000, fc)
        self.assertFalse(inline.page_is_stale(self.page, self.root, [fc]))
        self.at(3000, fc)
        self.assertTrue(inline.page_is_stale(self.page, self.root, [fc]))

    def test_missing_page_is_stale(self):
        self.page.unlink()
        self.assertTrue(inline.page_is_stale(self.page, self.root))


class PageScriptSyntaxTest(unittest.TestCase):
    def test_every_page_script_parses(self):
        # one syntax error stops the whole page, so check every file (needs Node.js; skipped without it)
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        js = pathlib.Path(__file__).resolve().parent.parent / "report" / "assets" / "js"
        for f in sorted(js.glob("*.js")):
            out = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, f"{f.name}: {out.stderr[:400]}")


if __name__ == "__main__":
    unittest.main()
