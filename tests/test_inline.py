"""Asset inlining tests:  python -m unittest discover tests"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import inline  # noqa: E402


class InlineAssetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "assets" / "js").mkdir(parents=True)
        (self.root / "assets" / "a.css").write_text("body{color:red}\n", encoding="utf-8")
        (self.root / "assets" / "js" / "a.js").write_text("var x='\\1 $1';\n", encoding="utf-8")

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


if __name__ == "__main__":
    unittest.main()
