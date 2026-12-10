"""Compact diagram nodes: size each box from its measured text plus one small, even padding.

Used by flowchart.py and flowchart_parts.py (SVG, Arial) and pit_figures.py (matplotlib, any units).
A node keeps its centre; its new size comes from its content. Connectors are drawn after all nodes and
any end that touched a node's old edge is moved to the node's new edge, so arrows still meet the boxes.
"""
import math
import pathlib

_FONTS = {}


def _font(size, bold):
    """Arial (or Arial Bold) at `size` px via Pillow; None when Pillow or the font is missing."""
    key = (round(size * 4), bold)
    if key not in _FONTS:
        try:
            from PIL import ImageFont
            name = "arialbd.ttf" if bold else "arial.ttf"
            path = next((p for p in (pathlib.Path("C:/Windows/Fonts") / name, pathlib.Path(name)) if p.exists()), name)
            _FONTS[key] = ImageFont.truetype(str(path), size * 4)  # 4x for sub-pixel precision
        except Exception:
            _FONTS[key] = None
    return _FONTS[key]


def text_width(s, size, bold=False):
    """Rendered width of `s` in px at `size` px (Arial); a safe estimate without Pillow."""
    f = _font(size, bold)
    if f is None:
        return len(s) * size * (0.6 if bold else 0.53)
    return f.getlength(s) / 4 * 1.04  # browsers hint small Arial a little wider than its outline width


def block(items, gap):
    """items = [(text, size, bold)] stacked lines -> (width, height) of the text block."""
    w = max(text_width(t, s, b) for t, s, b in items)
    h = sum(s for _, s, _ in items) + gap * (len(items) - 1)
    return w, h


def fit(kind, tw, th, px, py, ratio=3.0, slant=0.0):
    """Smallest node of `kind` that holds a tw x th text block with margins px (sides) and py (top/bottom).
    rect: plain box. para: parallelogram whose sides lean by `slant`. diamond: keeps width/height = ratio.
    oval: ellipse."""
    if kind == "rect":
        return tw + 2 * px, th + 2 * py
    if kind == "para":  # each text line is centred but one end of it meets a leaning side
        return tw + 2 * px + 2 * slant, th + 2 * py
    if kind == "diamond":  # the text block's corners must sit inside: x/a + y/b <= 1
        a = (tw / 2 + px) + (th / 2 + py) * ratio
        return 2 * a, 2 * a / ratio
    if kind == "oval":  # (x/a)^2 + (y/b)^2 <= 1 at the block's corner, with b giving room above and below
        b = th / 2 + py * 1.6
        a = (tw / 2 + px) / math.sqrt(1 - (th / 2 / b) ** 2)
        return 2 * a, 2 * b
    raise ValueError(kind)


class Snap:
    """Remember each node's old and new box; move connector ends from old edges to new edges."""

    def __init__(self, tol=4.0):
        self.nodes, self.tol = [], tol

    def add(self, cx, cy, w0, h0, w1, h1, inset=0.0):
        """inset: how far in from the box side a connector meets a leaning side (a parallelogram: half its slant)."""
        self.nodes.append(((cx - w0 / 2, cy - h0 / 2, cx + w0 / 2, cy + h0 / 2),
                           (cx - w1 / 2, cy - h1 / 2, cx + w1 / 2, cy + h1 / 2), inset))

    def point(self, x, y):
        t = self.tol
        for (l0, t0, r0, b0), (l1, t1, r1, b1), k in self.nodes:
            inx, iny = l0 - t <= x <= r0 + t, t0 - t <= y <= b0 + t
            if inx and abs(y - t0) <= t:
                return x, t1
            if inx and abs(y - b0) <= t:
                return x, b1
            if iny and abs(x - (l0 + k)) <= t:
                return l1 + k, y
            if iny and abs(x - (r0 - k)) <= t:
                return r1 - k, y
        return x, y

    def path(self, pts):
        pts = list(pts)
        if pts:
            pts[0] = self.point(*pts[0])
            pts[-1] = self.point(*pts[-1])
        return pts


def trim(path, margin):
    """Crop a PNG to its drawing plus one even white margin of `margin` px."""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).point(lambda v: 255 if v > 6 else 0).getbbox()
    if box:
        x0, y0, x1, y1 = box
        im.crop((max(0, x0 - margin), max(0, y0 - margin), min(im.width, x1 + margin), min(im.height, y1 + margin))).save(path)
