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
W, H, OY = 1240, 2250, 80
THEMES = {
    "css": dict(ink="var(--ink)", paper="var(--paper)", accent="var(--accent)", aink="var(--accent-ink)",
                tile="var(--tile)", muted="var(--muted)", bg=None),
    "light": dict(ink="#201b17", paper="#ffffff", accent="#1547c5", aink="#ffffff",
                  tile="#120f0a", muted="#6a6357", bg="#ffffff"),
}


def make_svg(meta=None, theme="css"):
    m = meta or {}
    T = THEMES[theme]
    rows, raw = m.get("rows", 56098), m.get("rows_raw", m.get("rows", 56175))
    trees, K, folds = m.get("trees", 100), m.get("blocks", 100), m.get("folds", 5)
    thr, nf = m.get("threshold", 10), m.get("n_features", 11)
    pos = round(m.get("positive_rate", 0.191) * 100)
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
        add(f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="{ink}" '
            f'stroke-width="2"{d} marker-end="url(#ah)"/>')

    def plain(pts):
        add(f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="{ink}" stroke-width="2"/>')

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
    proc(800, 325, 180, 60, "Discard row", "missing value (−9999)")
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
    proc(cx, 805, bw, 70, "Build geographic test regions", f"coordinates → km, K-means, K = {K}")
    note(805, ["Latitude and longitude are converted to kilometres.",
               f"K-means groups places into {K} regions. Coordinates are", "used only to build regions, never as predictors."], cx + bw / 2)
    arrow([(cx, 840), (cx, 940)])

    # ---- phase 2
    band(885, 1665, f"PHASE 2 · TRAIN AND TEST ({folds} ROUNDS)")
    proc(cx, 975, bw, 70, f"Split by region ({folds}-fold)", "whole regions are held out")
    note(975, ["Neighbouring places look alike, so a split by region is the",
               "fair test. Comparison run: a random split, which flatters", "the scores (neighbours end up on both sides)."], cx + bw / 2)
    arrow([(cx, 1010), (cx, 1055)])
    proc(cx, 1090, bw, 70, f"Round k of {folds}", f"train on {folds - 1}/{folds} of regions · test on 1/{folds}")
    arrow([(cx, 1125), (cx, 1170)])
    proc(cx, 1205, bw, 70, f"Train Random Forest ({trees} trees)", "on the training regions only", key=True)
    note(1205, ["Each tree learns from a bootstrap sample of the rows.",
                "Each split sees a random subset of the predictors.",
                "At least 3 locations per leaf. Class weights are balanced",
                f"for the minority unsafe class ({pos}% of locations)."], cx + bw / 2)
    arrow([(cx, 1240), (cx, 1285)])
    proc(cx, 1320, bw, 70, "Score the held-out regions", "trees vote → risk score from 0 to 1", key=True)
    note(1320, ["Every tree votes unsafe or safe.", "Risk score = share of trees that vote unsafe."], cx + bw / 2)
    arrow([(cx, 1355), (cx, 1400)])
    dec(cx, 1465, bw, 130, [(f"All {folds} rounds", 15, True, ink), ("finished?", 15, True, ink)])
    arrow([(cx - bw / 2, 1465), (205, 1465), (205, 1090), (cx - bw / 2, 1090)])
    t(250, 1456, "No", 12, True, ink)
    t(186, 1280, "next round", 12, False, T["muted"], "middle", extra='transform="rotate(-90 186 1280)"')
    arrow([(cx, 1530), (cx, 1565)]); t(cx + 10, 1553, "Yes", 12, True, ink, "start")
    proc(cx, 1600, bw, 70, "Collect out-of-fold risk scores", "one honest score per location")
    note(1600, ["Each location is scored once, by a model that", "never saw its region."], cx + bw / 2)
    arrow([(cx, 1635), (cx, 1735)])

    # ---- phase 3
    band(1680, 2170, "PHASE 3 · EVALUATE AND REPORT")
    proc(cx, 1775, bw, 80, "Measure performance", "ROC-AUC · PR-AUC · precision · recall · F1")
    note(1775, ["ROC-AUC: ranking skill (0.5 = chance, 1 = perfect).", "PR-AUC: precision across all cut-offs.",
                "Precision and recall in the riskiest 10% and 20%.", "F1: at cut-off 0.5 and at the best cut-off."], cx + bw / 2)
    arrow([(cx, 1815), (cx, 1855)])
    proc(cx, 1890, bw, 70, "Fit the final model on all data", "→ feature importance")
    note(1890, ["Importance shows which predictors the model relied on,", "not what causes arsenic."], cx + bw / 2)
    arrow([(cx, 1925), (cx, 1965)])
    data(cx, 2005, bw, 80, "Outputs", "ranked testing list · results file · report page")
    note(2005, ["Report page: map, ranked areas, country table,", "Philippine comparison. Laboratory tests confirm."], cx + bw / 2 - 11)
    arrow([(cx, 2045), (cx, 2083)])
    term(cx, 2110, bw, 54, "END: where to test first")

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
