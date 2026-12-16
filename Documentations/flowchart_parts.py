#!/usr/bin/env python3
"""
System flow chart parts 13A, 13B and 13C of the Final PIT document, drawn as SVG.

Same content and layout as the pictures first placed in the document (which had no source script),
in the diagram style used everywhere: white nodes, solid black borders, black text, oval start/end.
Each node hugs its text with one small, even padding (diagram_fit.py).
A key step has a thicker border instead of a colour; "[NEW]" in a title marks steps added since the
original flowchart.svg.

  python Documentations/flowchart_parts.py            # writes flowchart_part1.svg ... part3.svg here
  python Documentations/flowchart_parts.py --png      # also renders PNGs at the document's pixel size
                                                      # (needs Chrome and Node.js, see render())
"""
import argparse
import pathlib
import shutil
import subprocess
from xml.sax.saxutils import escape as E

import diagram_fit as fitlib

HERE = pathlib.Path(__file__).resolve().parent
SANS = "Arial, Helvetica, sans-serif"
BK, WH, KEY_W = "#000000", "#ffffff", 4.5


class Chart:
    """A small SVG builder. Coordinates are in a view box; the file is written at the document's pixel size."""

    def __init__(self, vw, vh, pw, ph, title_fs, sub_fs, note_fs):
        self.vw, self.vh, self.pw, self.ph = vw, vh, pw, ph
        self.tf, self.sf, self.nf = title_fs, sub_fs, note_fs
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="{pw}" height="{ph}">',
                    '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                    f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{BK}"/></marker></defs>',
                    f'<rect width="{vw}" height="{vh}" fill="{WH}"/>']
        self.snap, self.later = fitlib.Snap(), []  # connectors are drawn last, ends moved onto compact nodes

    def t(self, x, y, s, size, bold=False, anchor="middle", extra=""):
        self.out.append(f'<text x="{x}" y="{y}" font-family="{SANS}" font-size="{size}" font-weight="{700 if bold else 400}" '
                        f'fill="{BK}" text-anchor="{anchor}" {extra}>{E(s)}</text>')

    def _lines(self, cx, cy, items, gap=None):
        gap = self.sf * 0.55 if gap is None else gap
        total = sum(s for _, s, _ in items) + gap * (len(items) - 1)
        y = cy - total / 2
        for txt, size, bold in items:
            y += size
            self.t(cx, round(y - size * 0.17, 1), txt, size, bold)
            y += gap

    def _items(self, title, sub):
        return [(title, self.tf, True)] + ([(sub, self.sf, False)] if sub else [])

    def _fit(self, kind, items, gap=None, **kw):
        """Compact node size: measured text plus one small padding, scaled to this chart's text size."""
        gap = self.sf * 0.55 if gap is None else gap
        tw, th = fitlib.block(items, gap)
        return fitlib.fit(kind, tw, th, self.tf * 0.8, self.tf * 0.53, **kw)

    def proc(self, cx, cy, w, h, title, sub=None, key=False):
        items = self._items(title, sub)
        w1, h1 = self._fit("rect", items)
        self.snap.add(cx, cy, w, h, w1, h1)
        self.out.append(f'<rect x="{cx - w1 / 2:.1f}" y="{cy - h1 / 2:.1f}" width="{w1:.1f}" height="{h1:.1f}" rx="6" fill="{WH}" '
                        f'stroke="{BK}" stroke-width="{KEY_W if key else 2.5}"/>')
        self._lines(cx, cy, items)

    def data(self, cx, cy, w, h, title, sub=None, sk=24):
        items = self._items(title, sub)
        w1, h1 = self._fit("para", items, slant=sk)
        self.snap.add(cx, cy, w, h, w1, h1, inset=sk / 2)
        x0, x1, y0, y1 = cx - w1 / 2, cx + w1 / 2, cy - h1 / 2, cy + h1 / 2
        self.out.append(f'<polygon points="{x0 + sk:.1f},{y0:.1f} {x1:.1f},{y0:.1f} {x1 - sk:.1f},{y1:.1f} {x0:.1f},{y1:.1f}" fill="{WH}" '
                        f'stroke="{BK}" stroke-width="2.5" stroke-linejoin="round"/>')
        self._lines(cx, cy, items)

    def dec(self, cx, cy, w, h, items):
        w1, h1 = self._fit("diamond", items, gap=self.sf * 0.4, ratio=w / h)
        self.snap.add(cx, cy, w, h, w1, h1)
        self.out.append(f'<polygon points="{cx},{cy - h1 / 2:.1f} {cx + w1 / 2:.1f},{cy} {cx},{cy + h1 / 2:.1f} {cx - w1 / 2:.1f},{cy}" '
                        f'fill="{WH}" stroke="{BK}" stroke-width="2.5" stroke-linejoin="round"/>')
        self._lines(cx, cy, items, gap=self.sf * 0.4)

    def term(self, cx, cy, w, h, text):  # start / end: an oval
        items = [(text, self.tf, True)]
        w1, h1 = self._fit("oval", items)
        self.snap.add(cx, cy, w, h, w1, h1)
        self.out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{w1 / 2:.1f}" ry="{h1 / 2:.1f}" fill="{WH}" stroke="{BK}" stroke-width="2.5"/>')
        self._lines(cx, cy, items)

    def note(self, x, y0, w, h, lines, from_x, cy=None):
        cy = y0 + h / 2 if cy is None else cy
        px, py, lh = self.nf * 0.8, self.nf * 0.53, self.nf * 1.55
        w1 = max(fitlib.text_width(s_, self.nf) for s_ in lines) + 2 * px
        h1 = (len(lines) - 1) * lh + self.nf + 2 * py
        top = cy - h1 / 2
        self.later.append(lambda: self.out.append(f'<line x1="{self.snap.point(from_x, cy)[0]:.1f}" y1="{cy}" x2="{x}" y2="{cy}" stroke="{BK}" stroke-width="2" stroke-dasharray="9 7"/>'))
        self.out.append(f'<rect x="{x}" y="{top:.1f}" width="{w1:.1f}" height="{h1:.1f}" rx="4" fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        for i, s_ in enumerate(lines):
            self.t(x + px, round(top + py + self.nf * 0.83 + i * lh, 1), s_, self.nf, False, "start")

    def band(self, x, y, w, h, label):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{BK}" stroke-width="1.5"/>')
        self.t(x + 23, y + 31, label, self.sf, True, "start", 'letter-spacing="1.5"')

    def path(self, pts, head=True, dash=False):
        self.later.append(lambda: self._path(self.snap.path(pts), head, dash))

    def _path(self, pts, head, dash):
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.out.append(f'<path d="{d}" fill="none" stroke="{BK}" stroke-width="2.5" stroke-linejoin="round"'
                        + (' stroke-dasharray="9 7"' if dash else "") + (' marker-end="url(#ah)"' if head else "") + "/>")

    def arrow(self, x, y0, y1):
        self.path([(x, y0), (x, y1)])

    def header(self, x, title, sub, ty, sy, size, sub_size):
        self.t(x, ty, title, size, True, "start")
        self.t(x, sy, sub, sub_size, False, "start")

    def legend(self, x, y, w, h, s, new_line=False):
        """Shape key. s = text size; the swatches are drawn in the same style as the chart."""
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{WH}" stroke="{BK}" stroke-width="2.5"/>')
        cols = [x + 18, x + w * 0.355, x + w * 0.68]
        r1, r2 = y + h * (0.27 if new_line else 0.27 * 1.12), y + h * (0.57 if new_line else 0.66)
        sw, sh = s * 3.2, s * 1.35
        c0, c1, c2 = cols
        self.out.append(f'<ellipse cx="{c0 + sw / 2}" cy="{r1}" rx="{sw / 2}" ry="{sh / 2}" fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        self.out.append(f'<rect x="{c1}" y="{r1 - sh / 2}" width="{sw}" height="{sh}" rx="3" fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        self.out.append(f'<polygon points="{c2 + 9},{r1 - sh / 2} {c2 + sw},{r1 - sh / 2} {c2 + sw - 9},{r1 + sh / 2} {c2},{r1 + sh / 2}" '
                        f'fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        self.out.append(f'<polygon points="{c0 + sw / 2},{r2 - sh / 2} {c0 + sw},{r2} {c0 + sw / 2},{r2 + sh / 2} {c0},{r2}" '
                        f'fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        self.out.append(f'<line x1="{c1 - 4}" y1="{r2}" x2="{c1 + sw * 0.35}" y2="{r2}" stroke="{BK}" stroke-width="2" stroke-dasharray="5 4"/>')
        self.out.append(f'<rect x="{c1 + sw * 0.35}" y="{r2 - sh / 2}" width="{sw * 0.65}" height="{sh}" rx="3" fill="{WH}" stroke="{BK}" stroke-width="2"/>')
        self.out.append(f'<rect x="{c2}" y="{r2 - sh / 2}" width="{sw}" height="{sh}" rx="3" fill="{WH}" stroke="{BK}" stroke-width="{KEY_W}"/>')
        for cx_, cy_, lab in ((c0, r1, "Start / end"), (c1, r1, "Process"), (c2, r1, "Data in / out"),
                              (c0, r2, "Decision"), (c1, r2, "Note"), (c2, r2, "Key step")):
            self.t(cx_ + sw + 14, cy_ + s * 0.36, lab, s, False, "start")
        if new_line:
            r3 = y + h * 0.84
            self.t(c0, r3 + s * 0.36, "[NEW] in a title = added since the original flowchart.svg (commits 74db529–a0134c7)", s, False, "start")

    def svg(self):
        for draw in self.later:
            draw()
        self.later = []
        return "".join(self.out) + "</svg>"


def part1():
    """Part 1: data preparation and the two tests (document size 2728 x 3344 px)."""
    c = Chart(1736, 2129, 2728, 3344, title_fs=18.5, sub_fs=15, note_fs=15.5)
    c.header(28, "ML Pipeline Flowchart (Part 1): Data Preparation & Dual Validation",
             "Component design of flowchart.svg · 56,101 areas · 11 clues · 100 trees · 100 regions · 5 layouts", 49, 82, 27, 16.5)
    c.legend(1057, 16, 643, 104, 15)
    cx, w, nx, nw = 644, 552, 1057, 643
    c.band(22, 135, 1690, 905, "PHASE 1 · DATA PREPARATION")
    c.term(cx, 210, w, 66, "START: Eawag arsenic data set")
    c.arrow(cx, 243, 275)
    c.data(cx, 318, w, 84, "Read the CSV file", "56,179 rows · coordinates, As_ppb, 11 predictors")
    c.note(nx, 272, nw, 94, ["15 corrupted lines are skipped automatically.", "Columns used: Latitude, Longitude, As_ppb,",
                             "and the 11 environmental predictors."], cx + w / 2 - 12)
    c.arrow(cx, 360, 400)
    c.dec(cx, 478, w, 153, [("Row complete?", 18.5, True), ("coordinates, As_ppb and", 15, False), ("all 11 predictors present", 15, False)])
    c.path([(cx + w / 2, 478), (980, 478)]); c.t(948, 466, "No", 15, True)
    c.proc(1120, 478, 274, 76, "Discard row", "78 rows (−9999 = missing)")
    c.arrow(cx, 555, 598); c.t(660, 581, "Yes · 56,101 rows kept", 15, True, "start")
    c.dec(cx, 677, w, 153, [("Arsenic above 10 µg/L?", 18.5, True), ("(WHO guideline limit)", 15, False)])
    c.path([(cx - w / 2, 677), (311, 677)]); c.t(338, 666, "Yes", 15, True)
    c.path([(cx + w / 2, 677), (980, 677)]); c.t(948, 666, "No", 15, True)
    c.proc(181, 677, 253, 76, "y = 1 (unsafe)", "10,727 areas (19.1%)")
    c.proc(1120, 677, 274, 76, "y = 0 (safe)", "45,374 areas (80.9%)")
    c.path([(181, 715), (181, 780), (1120, 780), (1120, 715)], head=False)
    c.arrow(cx, 780, 813)
    c.proc(cx, 856, w, 84, "Select the 11 predictors (X)", "climate · water balance · terrain and soil")
    c.note(nx, 798, nw, 117, ["Climate: precip, temp, aridity.", "Water balance: PET, AET, Priestley–Taylor alpha.",
                              "Terrain & soil: TWI, clay_topsoil, sand_subsoil,", "pH_subsoil, fluvisols."], cx + w / 2, 856)
    c.arrow(cx, 898, 933)
    c.proc(cx, 976, w, 84, "Build geographic test regions", "coordinates → 3D globe (x, y, z), K-means, K = 100")
    c.note(nx, 930, nw, 93, ["3D globe distances hold across latitudes & date line.",
                             "K-means builds 100 regions across 5 layouts (seeds 0–4).",
                             "Coordinates never enter predictor matrix X."], cx + w / 2, 976)
    c.arrow(cx, 1018, 1123)
    c.band(22, 1067, 1690, 1033, "PHASE 2 · TEST THE MODEL TWICE (5 ROUNDS EACH)")
    c.proc(cx, 1167, w, 84, "Pick the next test", "A: random rows (comparison) · B: whole regions (5 layouts)")
    c.note(nx, 1120, nw, 93, ["Test A splits rows at random: neighbours leak across",
                              "train and test. Test B holds out 20 whole regions per",
                              "round across 5 layouts (the fair spatial test)."], cx + w / 2, 1167)
    c.arrow(cx, 1209, 1248)
    c.proc(cx, 1290, w, 82, "Split into 5 folds", "A: stratified random · B: GroupKFold (20 regions/fold)")
    c.arrow(cx, 1331, 1369)
    c.proc(cx, 1411, w, 82, "Round k of 5", "train on 4/5 · test on held-out 1/5")
    c.arrow(cx, 1452, 1492)
    c.proc(cx, 1537, w, 86, "Train Random Forest (100 trees)", "on the training part only", key=True)
    c.note(nx, 1490, nw, 93, ["Bootstrap sample per tree; 3 random clues per split.",
                              "At least 30 locations per leaf (tuned via experiments.py).",
                              "Balanced subsample weights for the 19.1% unsafe class."], cx + w / 2, 1537)
    c.arrow(cx, 1580, 1621)
    c.proc(cx, 1666, w, 86, "Score held-out fold (+ shuffle check)", "average leaf unsafe shares → 0 to 1", key=True)
    c.note(nx, 1619, nw, 93, ["Risk score = mean of 100 weighted leaf shares (not a %).",
                              "NEW in layout 0: also shuffles each clue twice on the",
                              "held-out regions to record permutation ROC-AUC drops."], cx + w / 2, 1666)
    c.arrow(cx, 1709, 1748)
    c.dec(cx, 1811, w, 124, [("All 5 rounds finished?", 18.5, True)])
    c.path([(cx - w / 2, 1811), (272, 1811), (272, 1411), (366, 1411)]); c.t(328, 1799, "No", 15, True)
    c.t(248, 1610, "next round", 15, False, "middle", 'transform="rotate(-90 248 1610)"')
    c.arrow(cx, 1873, 1910); c.t(660, 1896, "Yes", 15, True, "start")
    c.proc(cx, 1949, w, 76, "Collect out-of-fold risk scores", "one honest score per location, per test")
    c.arrow(cx, 1987, 2027)
    c.dec(cx, 2060, w, 64, [("Both tests done? (else Test B)", 18, True)])
    c.path([(cx - w / 2, 2060), (165, 2060), (165, 1167), (366, 1167)]); c.t(314, 2049, "No", 15, True)
    c.t(140, 1610, "Test B next", 15, False, "middle", 'transform="rotate(-90 140 1610)"')
    return c.svg()


def part2():
    """Part 2: evaluation, calibration and export (document size 2728 x 2552 px)."""
    c = Chart(1988, 1860, 2728, 2552, title_fs=21.5, sub_fs=17.5, note_fs=17.5)
    c.header(32, "ML Pipeline Flowchart (Part 2): Evaluation, Calibration & Export",
             "Includes post-flowchart.svg additions: honest F1, isotonic calibration, error map & Eawag check", 56, 95, 30, 19)
    c.legend(1210, 18, 738, 159, 17.5, new_line=True)
    cx, w, nx, nw = 737, 634, 1210, 738
    c.band(25, 198, 1937, 1634, "PHASE 3 · EVALUATE, CALIBRATE, COMPARE AND EXPORT")
    c.arrow(cx, 243, 296); c.t(760, 274, "From Phase 2 (Test A & Test B scores)", 17.5, True, "start")
    c.proc(cx, 349, w, 100, "Measure each test + Honest F1 [NEW]", "ROC-AUC · PR-AUC · Top-10%/20% · Cross-fitted F1")
    c.note(nx, 296, nw, 107, ["Honest F1 (0.432): picks each fold's cutoff on the other",
                              "4 folds so the cutoff never sees its own test answers",
                              "(best in-sample F1 = 0.441 at cutoff 0.44)."], cx + w / 2, 349)
    c.arrow(cx, 399, 450)
    c.proc(cx, 503, w, 100, "Compare Test A vs. Test B + 3 Baselines", "leakage gap (0.855 vs. 0.728 ± 0.009)", key=True)
    c.note(nx, 450, nw, 107, ["Tests Gradient Boosting (0.728), Logistic Regression",
                              "(0.710), Single Tree (0.596), and Random (0.500) on",
                              "the exact same unseen regions (RF layout 0 = 0.742)."], cx + w / 2, 503)
    c.arrow(cx, 553, 604)
    c.proc(cx, 657, w, 100, "Calibrate scores → probabilities [NEW]", "cross-fitted isotonic regression (Brier 0.175 → 0.138)")
    c.note(nx, 604, nw, 107, ["Maps raw class-weighted scores (0–1) to realistic",
                              "probabilities on unseen regions; beats base-rate",
                              "guessing (0.155) and builds 10-bin calibration table."], cx + w / 2, 657)
    c.arrow(cx, 707, 758)
    c.proc(cx, 811, w, 100, "Build error map & Eawag check [NEW]", "2° square misses/false alarms · Eawag GeoTIFF check")
    c.note(nx, 758, nw, 107, ["Counts missed unsafe (3,589) & flagged safe (14,478)",
                              "per 2° cell; compares ranking with Eawag's published",
                              "map at 55,423 locations (Spearman r = 0.644) & PH sites."], cx + w / 2, 811)
    c.arrow(cx, 861, 913)
    c.proc(cx, 965, w, 97, "Rank locations & compute budget table", "highest Test B score = test first · 5% budget steps")
    c.note(nx, 925, nw, 80, ["Top 10% (5,610 areas) finds 2,705 unsafe places vs.",
                             "1,073 at random (2.5× efficiency on layout 0)."], cx + w / 2, 965)
    c.arrow(cx, 1014, 1065)
    c.proc(cx, 1117, w, 99, "Fit final RF on all 56,101 rows", "save {model, features, calibrator} → model.joblib")
    c.note(nx, 1064, nw, 107, ["Atomic .tmp file swap prevents partial reads.",
                               "Impurity + permutation importances exported;",
                               "calibrator powers live probabilities in What if?."], cx + w / 2, 1117)
    c.arrow(cx, 1167, 1219)
    c.data(cx, 1274, w, 104, "Write Pipeline Outputs", "ranked_wells.csv · results.json · feature_importance.png", sk=28)
    c.arrow(cx, 1326, 1378)
    c.proc(cx, 1430, w, 100, "Build Self-Contained HTML Report", "build_report.py + inline.py + flowchart.py → report.html", key=True)
    c.note(nx, 1376, nw, 108, ["Inlines assets/report.css & 9 JS modules, injects",
                               "results.json, redraws dynamic SVG flowchart, and",
                               "archives snapshot to runs/<YYYY-MM-DD_HHMMSS>/."], cx + w / 2, 1430)
    c.arrow(cx, 1480, 1535)
    c.term(cx, 1585, w, 96, "END: Ranked Testing Triage & Web Report")
    c.note(nx, 1675, nw, 80, ["Rule: The model orders laboratory testing by risk;",
                              "only a physical laboratory test confirms well safety."], cx, 1715)
    return c.svg()


def part3():
    """Part 3: local server and Lab (document size 2728 x 2178 px)."""
    c = Chart(2156, 1722, 2728, 2178, title_fs=23, sub_fs=19, note_fs=18.5)
    c.header(35, "Interactive Web Server & Lab Flowchart (start_server.bat → serve.py)",
             "Local-only decision support workflow (127.0.0.1) · Report views, What-if scoring, and staged re-training", 61, 103, 32, 20.5)
    cx, w, nx, nw = 800, 679, 1312, 800
    c.band(27, 140, 2101, 1550, "PHASE 4 · INTERACTIVE LOCAL SERVER & LAB WORKFLOW (NEW SYSTEM FLOW)")
    c.term(cx, 240, w, 84, "START: Launch start_server.bat")
    c.arrow(cx, 282, 328)
    c.proc(cx, 386, w, 108, "Check port & page freshness", "stop old serve.py · pick 8000 or 8010–19 · rebuild if stale")
    c.note(nx, 327, nw, 117, ["Never stops foreign apps on port 8000.",
                              "If template/assets changed, rebuilds report.html from",
                              "results.json in seconds without retraining."], cx + w / 2, 386)
    c.arrow(cx, 440, 493)
    c.proc(cx, 549, w, 105, "Serve report.html on 127.0.0.1", "Host check + X-Requested-With: report CSRF guard", key=True)
    c.arrow(cx, 602, 659)
    c.dec(cx, 754, w, 184, [("Which user action", 23, True), ("in browser?", 23, True)])
    c.path([(cx - w / 2, 754), (304, 754), (304, 935)]); c.t(379, 735, "Report / History", 19, True)
    c.path([(cx, 846), (cx, 893), (965, 893), (965, 935)]); c.t(965, 878, "What if? Sliders", 19, True)
    c.path([(cx + w / 2, 754), (1660, 754), (1660, 935)]); c.t(1400, 735, "Run the model", 19, True)
    c.proc(304, 997, 496, 118, "Explore Report & History", "2° map · errors · budget · compare runs")
    c.proc(965, 997, 540, 118, "Adjust 11 Sliders or Click Map", "predict.clean() checks finite numbers", key=True)
    c.proc(1660, 997, 548, 118, "Validate Settings (POST /run)", "trees 10–300 · regions 10–300 · ≤51 clues")
    for x in (304, 965, 1660):
        c.arrow(x, 1056, 1143)
    c.data(304, 1202, 496, 111, "View / Print / Save Note", "GET /runs · POST /runs/<id>/note")
    c.data(965, 1202, 540, 111, "Score + Calibrated Chance", "live score, tested OOF score, save, CSV / PDF export")
    c.proc(1660, 1202, 548, 111, "Staged Run & Atomic Promote", "*.new.* → runs.promote() + archive()", key=True)
    c.path([(304, 1258), (304, 1368), (1660, 1368), (1660, 1258)], head=False)
    c.path([(965, 1258), (965, 1368)], head=False)
    c.arrow(cx, 1368, 1430)
    c.proc(cx, 1484, w, 100, "Update UI / Reload New Results", "status bar polls /status · frozen history snapshots kept")
    c.note(nx, 1441, nw, 86, ["Saved predictions append to predictions.jsonl;",
                              "CSV export prefixes = + - @ to block Excel injection."], cx + w / 2, 1484)
    c.arrow(cx, 1534, 1579)
    c.term(cx, 1627, w, 92, "END: Informed Testing Priority Decision")
    return c.svg()


PARTS = {"flowchart_part1": (part1, 2728, 3344), "flowchart_part2": (part2, 2728, 2552), "flowchart_part3": (part3, 2728, 2178)}


def render(svg_path, png_path, w, h):
    """SVG -> PNG at an exact pixel size, with headless Chrome driven by Node.js (render_svg.mjs)."""
    node = shutil.which("node")
    if not node:
        raise SystemExit("PNG output needs Node.js and Chrome; the SVG files were written.")
    subprocess.run([node, str(HERE / "render_svg.mjs"), str(svg_path), str(png_path), str(w), str(h)], check=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", default=str(HERE / "pit_figures"))
    a.add_argument("--png", action="store_true")
    args = a.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(exist_ok=True)
    for name, (fn, w, h) in PARTS.items():
        p = out / f"{name}.svg"
        p.write_text(fn(), encoding="utf-8")
        print("wrote", p.name)
        if args.png:
            render(p, p.with_suffix(".png"), w, h)
            fitlib.trim(p.with_suffix(".png"), 20)  # the drawing plus one even white margin
            print("wrote", p.with_suffix(".png").name)
