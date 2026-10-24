"""
Put the page's CSS and JS files back into the HTML, so report.html stays one self-contained file.

The template links its code (<link rel="stylesheet" href="assets/..."> and <script src="assets/...">),
so it opens fine on its own while editing. build_report.py and serve.py call inline_assets() to
turn each link into an inline <style> or <script>, which keeps saved runs frozen snapshots.
"""
import pathlib
import re

CSS = re.compile(r'<link rel="stylesheet" href="(assets/[\w/.-]+\.css)">')
JS = re.compile(r'<script src="(assets/[\w/.-]+\.js)"></script>')


def _read(root, rel):
    root = pathlib.Path(root).resolve()
    path = (root / rel).resolve()
    if root / "assets" not in path.parents:  # only files inside assets/, never ../
        raise ValueError(f"asset outside assets/: {rel}")
    return path.read_text(encoding="utf-8")


def inline_assets(html, root):
    """Replace asset links with their file contents. `root` is the folder that holds assets/."""
    def style(m):
        return "<style>\n" + _read(root, m.group(1)) + "</style>"

    def script(m):
        code = _read(root, m.group(1))
        if "</script" in code.lower():  # would end the inline <script> early
            raise ValueError(f"{m.group(1)} contains </script, which cannot be inlined")
        return "<script>\n" + code + "</script>"

    return JS.sub(script, CSS.sub(style, html))  # functions, not strings: file text is never read as regex escapes
