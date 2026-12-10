#!/usr/bin/env python3
"""
Flowchart of the Random Forest pipeline, drawn as SVG (no extra packages needed).

  python flowchart.py                      # writes flowchart.svg (white background, ready for documents)
  python flowchart.py --results results.json

build_report.py also calls make_svg() so the flowchart on the page always matches the last run
(trees, regions, folds, number of rows).
"""
import argparse
import json
import pathlib
from xml.sax.saxutils import escape as E

SANS = "Arial, Helvetica, sans-serif"
MONO = "'Courier New', monospace"
CREAM = "#eee6d8"
W, H, OY = 1240, 2800, 80
THEMES = {
    "css": dict(ink="var(--ink)", paper="var(--paper)", accent="var(--accent)", aink="var(--accent-ink)",
                tile="var(--tile)", muted="var(--muted)", bg=None),
    "light": dict(ink="#201b17", paper="#ffffff", accent="#1547c5", aink="#ffffff",
                  tile="#120f0a", muted="#6a6357", bg="#ffffff"),
}


def elbow_path(pts, r=12):
    """SVG path through orthogonal points with rounded corners (an elbow connector)."""
    d = f"M{pts[0][0]},{pts[0][1]}"
    for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
        a = min(r, (abs(x1 - x0) + abs(y1 - y0)) / 2, (abs(x2 - x1) + abs(y2 - y1)) / 2)
        sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        tx, ty = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        d += f" L{x1 - sx * a},{y1 - sy * a} Q{x1},{y1} {x1 + tx * a},{y1 + ty * a}"
    return d + f" L{pts[-1][0]},{pts[-1][1]}"


def make_svg(meta=None, theme="css"):
    m = meta or {}
    T = THEMES[theme]
    rows, raw = m.get("rows", 56098), m.get("rows_raw", m.get("rows", 56175))
    trees, K, folds = m.get("trees", 100), m.get("blocks", 100), m.get("folds", 5)
    thr, nf = m.get("threshold", 10), m.get("n_features", 11)
    pos = round(m.get("positive_rate", 0.191) * 100)
    cut = m.get("best_f1_cutoff", 0.19)
    reps = m.get("repeats", 1)
    ink, paper, acc = T["ink"], T["paper"], T["accent"]
    out = []
    add = out.append

    def t(x, y, s, size=13, bold=False, fill=None, anchor="middle", font=SANS, extra=""):
        add(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{700 if bold else 400}" '
            f'fill="{fill or ink}" text-anchor="{anchor}" {extra}>{E(s)}</text>')

    def lines(cx, cy, items, anchor="middle", gap=4):
        total = sum(s for _, s, _, _ in items) + gap * (len(items) - 1)
        y = cy - total / 2
        for txt, size, bold, fill in items:
            y += size
            t(cx, y - 2, txt, size, bold, fill, anchor)
            y += gap

    def arrow(pts, dash=False):
        d = ' stroke-dasharray="6 5"' if dash else ""
        add(f'<path d="{elbow_path(pts)}" fill="none" stroke="{ink}" stroke-width="2"{d} marker-end="url(#ah)"/>')

    def plain(pts):
        add(f'<path d="{elbow_path(pts)}" fill="none" stroke="{ink}" stroke-width="2"/>')

    def proc(cx, cy, w, h, title, sub=None, key=False):
        add(f'<rect x="{cx - w / 2}" y="{cy - h / 2}" width="{w}" height="{h}" rx="5" '
            f'fill="{acc if key else paper}" stroke="{ink}" stroke-width="2"/>')
        fg = T["aink"] if key else ink
        lines(cx, cy, [(title, 15, True, fg)] + ([(sub, 12.5, False, fg if key else T["muted"])] if sub else []))

    def data(cx, cy, w, h, title, sub=None, sk=22):
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        add(f'<polygon points="{x0 + sk},{y0} {x1},{y0} {x1 - sk},{y1} {x0},{y1}" fill="{paper}" stroke="{ink}" stroke-width="2"/>')
        lines(cx, cy, [(title, 15, True, ink)] + ([(sub, 12.5, False, T["muted"])] if sub else []))

    def dec(cx, cy, w, h, items):
        add(f'<polygon points="{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}" '
            f'fill="{paper}" stroke="{ink}" stroke-width="2"/>')
        lines(cx, cy, items, gap=3)

    def term(cx, cy, w, h, text):
        add(f'<rect x="{cx - w / 2}" y="{cy - h / 2}" width="{w}" height="{h}" rx="{h / 2}" fill="{T["tile"]}" stroke="{ink}" stroke-width="2"/>')
        t(cx, cy + 5, text, 15, True, CREAM)

    def note(cy, text_lines, from_x, x=760, w=440):
        h = len(text_lines) * 17 + 18
        y = cy - h / 2
        add(f'<line x1="{from_x}" y1="{cy}" x2="{x}" y2="{cy}" stroke="{ink}" stroke-width="1.5" stroke-dasharray="4 4" opacity=".7"/>')
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="none" stroke="{ink}" stroke-width="1.5" stroke-dasharray="5 4" opacity=".75"/>')
        for i, s in enumerate(text_lines):
            t(x + 14, y + 22 + i * 17, s, 12.5, False, ink, "start")

    def band(y0, y1, label):
        add(f'<rect x="14" y="{y0}" width="{W - 28}" height="{y1 - y0}" rx="6" fill="{acc}" fill-opacity=".05" '
            f'stroke="{acc}" stroke-opacity=".45" stroke-width="1.5" stroke-dasharray="8 5"/>')
        t(30, y0 + 24, label, 12, True, acc, "start", MONO, 'letter-spacing="2"')

    cx, bw = 470, 400
    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        + (f'width="{W}" height="{H}" ' if theme == "light" else "")
        + f'role="img" aria-label="Flowchart of the Random Forest pipeline for groundwater arsenic risk">')
    add(f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{ink}"/></marker></defs>')
    if T["bg"]:
        add(f'<rect width="{W}" height="{H}" fill="{T["bg"]}"/>')
    t(30, 44, "Random Forest pipeline: groundwater arsenic risk", 26, True, ink, "start")
    t(30, 68, "From the Eawag data set to a ranked list of where to test first", 13.5, False, T["muted"], "start")
    add(f'<g transform="translate(0,{OY})">')

    # legend
    add(f'<rect x="760" y="22" width="440" height="100" rx="4" fill="none" stroke="{ink}" stroke-width="1.5"/>')
    lx = [775, 895, 1015]
    add(f'<rect x="{lx[0]}" y="36" width="38" height="18" rx="9" fill="{T["tile"]}" stroke="{ink}" stroke-width="1.5"/>')
    add(f'<rect x="{lx[1]}" y="36" width="38" height="18" rx="3" fill="{paper}" stroke="{ink}" stroke-width="1.5"/>')
    add(f'<polygon points="{lx[2] + 8},36 {lx[2] + 38},36 {lx[2] + 30},54 {lx[2]},54" fill="{paper}" stroke="{ink}" stroke-width="1.5"/>')
    add(f'<polygon points="{lx[0] + 19},76 {lx[0] + 38},89 {lx[0] + 19},102 {lx[0]},89" fill="{paper}" stroke="{ink}" stroke-width="1.5"/>')
    add(f'<rect x="{lx[1]}" y="78" width="38" height="18" rx="3" fill="none" stroke="{ink}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    add(f'<rect x="{lx[2]}" y="78" width="38" height="18" rx="3" fill="{acc}" stroke="{ink}" stroke-width="1.5"/>')
    for x, y, s in ((lx[0], 50, "Start / end"), (lx[1], 50, "Process"), (lx[2], 50, "Data in / out"),
                    (lx[0], 93, "Decision"), (lx[1], 93, "Note"), (lx[2], 93, "Key step")):
        t(x + 46, y, s, 12, False, ink, "start")

    # ---- phase 1
    band(20, 870, "PHASE 1 · DATA PREPARATION")
    term(cx, 84, bw, 54, "START: Eawag arsenic data set")
    arrow([(cx, 111), (cx, 140)])
    data(cx, 175, bw, 70, "Read the CSV file", f"{raw:,} rows · coordinates, arsenic value, predictors")
    note(180, ["Corrupted lines are skipped.", "Columns used: latitude, longitude, arsenic value", f"(As_ppb) and the {nf} predictors."], cx + bw / 2 - 11)
    arrow([(cx, 210), (cx, 260)])
    dec(cx, 325, bw, 130, [("Row complete?", 15, True, ink), ("coordinates, arsenic value and", 12, False, T["muted"]), (f"all {nf} predictors present", 12, False, T["muted"])])
    arrow([(cx + bw / 2, 325), (710, 325)]); t(692, 316, "No", 12, True, ink)
    proc(800, 325, 180, 60, "Discard row", f"{raw - rows:,} rows (−9999 = missing)")
    arrow([(cx, 390), (cx, 440)]); t(cx + 10, 418, "Yes", 12, True, ink, "start")
    t(cx + 50, 418, f"{rows:,} rows kept", 12, False, T["muted"], "start")
    dec(cx, 505, bw, 130, [("Arsenic above", 15, True, ink), (f"{thr:g} µg/L?", 15, True, ink), ("(WHO guideline limit)", 12, False, T["muted"])])
    arrow([(cx - bw / 2, 505), (230, 505)]); t(250, 496, "Yes", 12, True, ink)
    arrow([(cx + bw / 2, 505), (710, 505)]); t(692, 496, "No", 12, True, ink)
    proc(140, 505, 180, 60, "y = 1", "unsafe")
    proc(800, 505, 180, 60, "y = 0", "safe")
    plain([(140, 535), (140, 610), (cx, 610)]); plain([(800, 535), (800, 610), (cx, 610)])
    arrow([(cx, 610), (cx, 655)])
    proc(cx, 690, bw, 70, f"Select the {nf} predictors (X)", "climate · water balance · terrain and soil")
    note(690, ["Climate: rainfall, temperature, aridity (a dryness index).",
               "Water balance: PET and AET (potential and actual evapo-",
               "transpiration), Priestley–Taylor alpha (actual ÷ potential).",
               "Terrain and soil: TWI (topographic wetness index), clay in",
               "topsoil, sand in subsoil, subsoil pH, fluvisols (river soils)."], cx + bw / 2)
    arrow([(cx, 725), (cx, 770)])
    proc(cx, 805, bw, 70, "Build geographic test regions", f"coordinates → globe (x, y, z), K-means, K = {K}")
    note(805, ["Places go on a globe, so distances hold everywhere.",
               f"K-means groups places into {K} regions, in {reps} layouts.", "Coordinates build regions only, never predictors."], cx + bw / 2)
    arrow([(cx, 840), (cx, 940)])

    # ---- phase 2
    band(885, 1965, f"PHASE 2 · TEST THE MODEL TWICE ({folds} ROUNDS EACH)")
    proc(cx, 975, bw, 70, "Pick the next test", "A: random rows (comparison) · B: whole regions")
    note(975, ["Test A splits rows at random: neighbours land on both",
               "sides, so its scores look too good. Test B holds out",
               f"whole regions, on {reps} layouts: the fair test."], cx + bw / 2)
    arrow([(cx, 1010), (cx, 1055)])
    proc(cx, 1090, bw, 70, f"Split into {folds} folds", f"A: random rows · B: {K // folds} regions per fold")
    arrow([(cx, 1125), (cx, 1170)])
    proc(cx, 1205, bw, 70, f"Round k of {folds}", f"train on {folds - 1}/{folds} · test on the other 1/{folds}")
    arrow([(cx, 1240), (cx, 1285)])
    proc(cx, 1320, bw, 70, f"Train Random Forest ({trees} trees)", "on the training part only", key=True)
    note(1320, ["Each tree learns from a bootstrap sample of the rows.",
                "Each split sees a random subset of the predictors.",
                "At least 30 locations per leaf. Class weights are balanced",
                f"for the minority unsafe class ({pos}% of locations)."], cx + bw / 2)
    arrow([(cx, 1355), (cx, 1400)])
    proc(cx, 1435, bw, 70, "Score the held-out part", "average of the tree scores → 0 to 1", key=True)
    note(1435, ["Each tree gives a score: the weighted share of unsafe",
                "places in the leaf where the location lands.",
                "Risk score = average of all tree scores. Not a % chance."], cx + bw / 2)
    arrow([(cx, 1470), (cx, 1515)])
    dec(cx, 1580, bw, 130, [(f"All {folds} rounds", 15, True, ink), ("finished?", 15, True, ink)])
    arrow([(cx - bw / 2, 1580), (205, 1580), (205, 1205), (cx - bw / 2, 1205)])
    t(250, 1571, "No", 12, True, ink)
    t(186, 1395, "next round", 12, False, T["muted"], "middle", extra='transform="rotate(-90 186 1395)"')
    arrow([(cx, 1645), (cx, 1680)]); t(cx + 10, 1668, "Yes", 12, True, ink, "start")
    proc(cx, 1715, bw, 70, "Collect out-of-fold risk scores", "one score per location, per test")
    note(1715, ["Each location is scored once, by a model that", "never saw it (test A) or its region (test B)."], cx + bw / 2)
    arrow([(cx, 1750), (cx, 1795)])
    dec(cx, 1860, bw, 130, [("Both tests", 15, True, ink), ("done?", 15, True, ink)])
    arrow([(cx - bw / 2, 1860), (120, 1860), (120, 975), (cx - bw / 2, 975)])
    t(250, 1851, "No", 12, True, ink)
    t(101, 1420, "test B next", 12, False, T["muted"], "middle", extra='transform="rotate(-90 101 1420)"')
    arrow([(cx, 1925), (cx, 2035)]); t(cx + 10, 1950, "Yes", 12, True, ink, "start")

    # ---- phase 3
    band(1980, 2690, "PHASE 3 · EVALUATE AND REPORT")
    proc(cx, 2075, bw, 80, "Measure each test", "ROC-AUC · PR-AUC · precision · recall · F1")
    note(2075, ["ROC-AUC: ranking skill (0.5 = chance, 1 = perfect).", "PR-AUC: precision across all cut-offs.",
                "Precision and recall in the riskiest 10% and 20%.", "F1: at cut-off 0.5 and at the best cut-off."], cx + bw / 2)
    arrow([(cx, 2115), (cx, 2155)])
    proc(cx, 2190, bw, 70, "Compare test A with test B", "the gap = how much a random test overstates", key=True)
    note(2190, ["Same model, same data, only the split differs.", "Test B (mean ± spread over layouts) is reported,", "beside simpler models tested on the same regions."], cx + bw / 2)
    arrow([(cx, 2225), (cx, 2265)])
    proc(cx, 2300, bw, 70, "Rank locations by test B score", "highest score = test first")
    note(2300, [f"Best cut-off for F1 = {cut:g}: places above it", "go on the 'test first' side."], cx + bw / 2)
    arrow([(cx, 2335), (cx, 2375)])
    proc(cx, 2410, bw, 70, "Fit the final model on all data", "→ feature importance · saved model")
    note(2410, ["Importance shows which predictors the model relied on,", "not what causes arsenic. The saved model powers What if?."], cx + bw / 2)
    arrow([(cx, 2445), (cx, 2485)])
    data(cx, 2525, bw, 80, "Outputs", "ranked testing list · results file · report page")
    note(2525, ["Report page: map, ranked areas, country table,", "Philippine comparison. Laboratory tests confirm."], cx + bw / 2 - 11)
    arrow([(cx, 2565), (cx, 2603)])
    term(cx, 2630, bw, 54, "END: where to test first")

    add("</g></svg>")
    return "".join(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--results", default="results.json")
    a.add_argument("--out", default="flowchart.svg")
    args = a.parse_args()
    meta = json.loads(pathlib.Path(args.results).read_text())["meta"] if pathlib.Path(args.results).exists() else {}
    pathlib.Path(args.out).write_text(make_svg(meta, "light"), encoding="utf-8")
    print(f"Wrote {args.out}")
