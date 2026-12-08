"""
Put the page's CSS and JS files back into the HTML, so report.html stays one self-contained file.

The template links its code (<link rel="stylesheet" href="assets/..."> and <script src="assets/...">),
so it opens fine on its own while editing. build_report.py and serve.py call inline_assets() to
turn each link into an inline <style> or <script>, which keeps saved runs frozen snapshots.
"""
import base64
import pathlib
import re

CSS = re.compile(r'<link rel="stylesheet" href="(assets/[\w/.-]+\.css)">')
JS = re.compile(r'<script src="(assets/[\w/.-]+\.js)"></script>')
ICON = re.compile(r'<link rel="icon" type="image/svg\+xml" href="(assets/[\w/.-]+\.svg)">')


def _read(root, rel):
    root = pathlib.Path(root).resolve()
    path = (root / rel).resolve()
    if root / "assets" not in path.parents:  # only files inside assets/, never ../
        raise ValueError(f"asset outside assets/: {rel}")
    return path.read_text(encoding="utf-8")


def page_is_stale(page, root, extra=()):
    """True when the built page is missing or older than report_template.html, any assets/ file,
    or any `extra` source such as Documentations/flowchart.py (build_report.py draws it into the page)."""
    page, root = pathlib.Path(page), pathlib.Path(root)
    if not page.is_file():
        return True
    sources = ([root / "report_template.html", *map(pathlib.Path, extra)]
               + [p for p in (root / "assets").rglob("*") if p.is_file()])
    newest = max((p.stat().st_mtime for p in sources if p.is_file()), default=0)
    return newest > page.stat().st_mtime


ASSET_TYPES = {".css": "text/css", ".js": "application/javascript", ".svg": "image/svg+xml"}


def asset_path(root, url_path):
    """Safe (path, content_type) for a GET /assets/... request, or None (blocks ../ and unknown files)."""
    rel = (url_path or "").split("?", 1)[0].lstrip("/")
    if not rel.startswith("assets/"):
        return None
    assets = (pathlib.Path(root) / "assets").resolve()
    p = (pathlib.Path(root) / rel).resolve()
    if assets not in p.parents or not p.is_file() or p.suffix not in ASSET_TYPES:
        return None
    return p, ASSET_TYPES[p.suffix]


def inline_assets(html, root):
    """Replace asset links with their file contents. `root` is the folder that holds assets/."""
    def style(m):
        return "<style>\n" + _read(root, m.group(1)) + "</style>"

    def script(m):
        code = _read(root, m.group(1))
        if "</script" in code.lower():  # would end the inline <script> early
            raise ValueError(f"{m.group(1)} contains </script, which cannot be inlined")
        return "<script>\n" + code + "</script>"

    def icon(m):
        b64 = base64.b64encode(_read(root, m.group(1)).encode("utf-8")).decode("ascii")
        return f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{b64}">'

    return ICON.sub(icon, JS.sub(script, CSS.sub(style, html)))  # functions, not strings: file text is never read as regex escapes
