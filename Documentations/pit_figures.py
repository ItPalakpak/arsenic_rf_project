"""Draw the simple figures for the Final PIT document.

Every number comes from the system's own outputs: results.json (last run) and
ranked_wells.csv (test B scores, region layout 0). Nothing is typed in by hand.
Run from the project folder:  python Documentations/pit_figures.py
Writes PNGs to Documentations/pit_figures/.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon
from matplotlib.path import Path

import diagram_fit as fitlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "pit_figures")

# reference palette (dataviz skill, light mode): slot 1 blue, slot 2 orange; grays for context
BLUE, ORANGE, GRAY, INK, MUTED = "#257de0", "#f47230", "#9c9c9c", "#191919", "#666666"
LIGHT = "#e8f1fc"
# diagrams (flow charts, architecture, tree): white nodes, solid black borders, black text, no colour fills,
# and the same border width on every box
BK = "#000000"
DIAGRAMS = {"fig01_preparation.png", "fig02_forest.png", "fig03_workflow.png", "fig04_architecture.png", "fig_tree_example.png"}
ONLY = None  # set by --diagrams: redraw only the diagram figures
CONFUSION = None  # --confusion TP,FN,FP,TN: redraw only Figure 6 from the counts the document quotes,
# for when ranked_wells.csv already belongs to a newer run
RESULTS = os.path.join(ROOT, "outputs", "results.json")  # --results: draw from another run (e.g. the one the document quotes)

plt.rcParams.update({
    "font.family": ["Arial", "Liberation Sans", "DejaVu Sans"], "font.size": 11, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#cccccc",
    "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 200,
})

PLAIN = {  # plain names for the 11 clues
    "twi": "Wet, low ground (TWI)", "fluvisols": "Young river soils",
    "pet": "Possible water loss (PET)", "aet": "Actual water loss (AET)",
    "pH_subsoil": "Deep-soil acidity (pH)", "precip": "Rainfall", "aridity": "Dryness",
    "clay_topsoil": "Clay at the surface", "sand_subsoil": "Sand at 2 m deep",
    "alpha_Priestley_Taylor": "Water-loss ratio", "temp": "Temperature",
}


PENDING, SNAP = [], None  # diagram connectors wait until every box has its compact size
PAD_X, PAD_Y = 8, 5      # one small padding around the text of every diagram box, in points
MARGIN = 0.06            # white margin around every saved figure, in inches


def save(fig, name):
    global SNAP
    for draw in PENDING:
        draw()
    PENDING.clear(); SNAP = None
    if ONLY is not None and name not in ONLY:
        plt.close(fig)
        return
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight", pad_inches=MARGIN, facecolor="white")
    trim(path, round(MARGIN * fig.dpi))
    plt.close(fig)
    print("wrote", name)


def trim(path, margin):
    """Crop a saved PNG to its drawing plus one even white margin (matplotlib keeps empty axes area)."""
    fitlib.trim(path, margin)


def elbow(ax, pts, r=0.12, color=BK, lw=1.6, head=True, ls="-"):
    """Arrow along orthogonal points (right angles only) with rounded corners: an elbow connector.
    Drawn when the figure is saved, with its ends moved onto the compact boxes."""
    PENDING.append(lambda: _elbow(ax, SNAP.path(pts) if SNAP else pts, r, color, lw, head, ls))


def _elbow(ax, pts, r, color, lw, head, ls):
    pts = [(float(x), float(y)) for x, y in pts]
    verts, codes = [pts[0]], [Path.MOVETO]
    for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
        a = min(r, (abs(x1 - x0) + abs(y1 - y0)) / 2, (abs(x2 - x1) + abs(y2 - y1)) / 2)
        sgn = lambda v: (v > 0) - (v < 0)
        verts += [(x1 - sgn(x1 - x0) * a, y1 - sgn(y1 - y0) * a), (x1, y1),
                  (x1 + sgn(x2 - x1) * a, y1 + sgn(y2 - y1) * a)]
        codes += [Path.LINETO, Path.CURVE3, Path.CURVE3]
    verts.append(pts[-1]); codes.append(Path.LINETO)
    ax.add_patch(FancyArrowPatch(path=Path(verts, codes), arrowstyle="-|>" if head else "-",
                                 mutation_scale=14, color=color, lw=lw, ls=ls, shrinkA=0, shrinkB=0))


def _px(ax, pts):
    """Points -> data units on this axis (x, y)."""
    d = ax.figure.dpi / 72 * pts
    (x0, y0), (x1, y1) = ax.transData.inverted().transform([(0, 0), (d, d)])
    return abs(x1 - x0), abs(y1 - y0)


def stack(ax, cx, cy, items, gap=3, ha="center"):
    """Lines [(text, size, bold)] stacked and centred on (cx, cy); returns the text block's box in data units."""
    r = ax.figure.canvas.get_renderer()
    ts = [ax.text(cx, cy, s_, ha=ha, va="center", fontsize=fs, fontweight="bold" if b else "normal", color=BK,
                  linespacing=1.3) for s_, fs, b in items]
    hs = [t.get_window_extent(r).height for t in ts]
    g = gap * ax.figure.dpi / 72
    inv = ax.transData.inverted()
    xd, yd = ax.transData.transform((cx, cy))
    top = yd + (sum(hs) + g * (len(ts) - 1)) / 2
    for t, h in zip(ts, hs):
        t.set_position((cx, inv.transform((xd, top - h / 2))[1])); top -= h + g
    bb = [t.get_window_extent(r).transformed(inv) for t in ts]
    return min(b.x0 for b in bb), min(b.y0 for b in bb), max(b.x1 for b in bb), max(b.y1 for b in bb)


def fit_box(ax, block, old, lw=2, slant=0.0, rs=0.08):
    """Draw a box hugging `block` (x0, y0, x1, y1) with the small padding; remember old -> new for connectors.
    slant > 0 draws a parallelogram (data in / out). Returns the new box."""
    px, py = _px(ax, PAD_X)[0], _px(ax, PAD_Y)[1]
    x0, y0, x1, y1 = block[0] - px - slant, block[1] - py, block[2] + px + slant, block[3] + py
    if slant:
        ax.add_patch(Polygon([(x0 + slant, y1), (x1, y1), (x1 - slant, y0), (x0, y0)], fc="white", ec=BK, lw=lw, zorder=0.9))
    else:  # under the icons and text drawn before it
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle=f"round,pad=0,rounding_size={rs}",
                                    fc="white", ec=BK, lw=lw, zorder=0.9))
    if SNAP is not None and old:
        ox0, oy0, ox1, oy1 = old
        SNAP.nodes.append(((ox0, oy0, ox1, oy1), (x0, y0, x1, y1), slant / 2 if slant else 0.0))
    return x0, y0, x1, y1


def snapping(tol=0.06):
    global SNAP
    SNAP = fitlib.Snap(tol)


def flow(name, steps, title, rows=1):
    """Boxes joined by arrows. steps = [(heading, detail)]."""
    per = -(-len(steps) // rows)
    w, h, gap = 3.0, 1.5, 0.7
    fig, ax = plt.subplots(figsize=(per * (w + gap) * 0.95, rows * 2.3 + 0.6))
    ax.set_xlim(-0.2, per * (w + gap)); ax.set_ylim(-rows * 2.2, 0.9); ax.axis("off")
    ttl = ax.text(0, 0.55, title, fontsize=13, fontweight="bold", color=BK, va="bottom")
    pos = []
    for i, (head, detail) in enumerate(steps):
        r, c = divmod(i, per)
        if r % 2:  # snake layout: second row runs right to left
            c = per - 1 - c
        x, y = c * (w + gap), -r * 2.2 - h
        blk = stack(ax, x + w / 2, y + h / 2, [(f"{i + 1}. {head}", 11.5, True), (detail, 9.5, False)], gap=5)
        pos.append(fit_box(ax, blk, None))
    ttl.set_position((min(p[0] for p in pos), max(p[3] for p in pos) + 0.3))  # title just above the compact boxes
    for (a0, b0, a1, b1), (c0, d0, c1, d1) in zip(pos, pos[1:]):  # compact boxes: arrows from edge to edge
        if abs((b0 + b1) - (d0 + d1)) < 0.5:  # same row
            ym = (b0 + b1) / 2
            a, b = ((a1, ym), (c0, ym)) if c0 > a1 else ((a0, ym), (c1, ym))
        else:
            xm = (a0 + a1) / 2
            a, b = (xm, b0), (xm, d1)
        elbow(ax, [a, b], color=BK)
    save(fig, name)


def icon(ax, kind, cx, cy, col, s=0.17):
    """Small line icons for the architecture boxes (drawn, so no image files are needed)."""
    from matplotlib.patches import Circle, Ellipse, Rectangle, Wedge
    lw = 1.6
    if kind == "person":
        ax.add_patch(Circle((cx, cy + s * 0.55), s * 0.38, fc="none", ec=col, lw=lw))
        ax.add_patch(Wedge((cx, cy - s * 0.75), s * 0.8, 0, 180, fc="none", ec=col, lw=lw))
    elif kind == "browser":
        ax.add_patch(Rectangle((cx - s, cy - s * 0.8), 2 * s, 1.6 * s, fc="none", ec=col, lw=lw))
        ax.plot([cx - s, cx + s], [cy + s * 0.4] * 2, color=col, lw=lw)
        for k in range(3):
            ax.add_patch(Circle((cx - s * 0.75 + k * s * 0.3, cy + s * 0.6), s * 0.08, fc=col, ec="none"))
        ax.add_patch(Rectangle((cx - s * 0.75, cy - s * 0.6), s * 0.6, s * 0.75, fc=col, ec="none"))
    elif kind == "sliders":
        for k, kx in enumerate((0.4, -0.35, 0.15)):
            y = cy + s * 0.65 - k * s * 0.65
            ax.plot([cx - s, cx + s], [y, y], color=col, lw=lw)
            ax.add_patch(Circle((cx + kx * s, y), s * 0.2, fc="white", ec=col, lw=lw, zorder=5))
    elif kind == "server":
        for k in range(2):
            y = cy - s * 0.85 + k * s * 0.9
            ax.add_patch(FancyBboxPatch((cx - s, y), 2 * s, s * 0.75, boxstyle="round,pad=0,rounding_size=0.03",
                                        fc="none", ec=col, lw=lw))
            ax.add_patch(Circle((cx - s * 0.6, y + s * 0.375), s * 0.1, fc=col, ec="none"))
            ax.plot([cx - s * 0.2, cx + s * 0.7], [y + s * 0.375] * 2, color=col, lw=lw)
    elif kind == "shield":
        ax.add_patch(Polygon([(cx, cy + s), (cx + s * 0.85, cy + s * 0.6), (cx + s * 0.7, cy - s * 0.4), (cx, cy - s),
                              (cx - s * 0.7, cy - s * 0.4), (cx - s * 0.85, cy + s * 0.6)], fc="none", ec=col, lw=lw))
        ax.plot([cx - s * 0.4, cx - s * 0.08, cx + s * 0.45], [cy, cy - s * 0.35, cy + s * 0.35], color=col, lw=lw)
    elif kind == "gear":
        import numpy as np
        a = np.linspace(0, 2 * np.pi, 33)[:-1]
        rr = np.where((np.arange(32) // 2) % 2 == 0, s, s * 0.72)
        ax.add_patch(Polygon(np.c_[cx + rr * np.cos(a), cy + rr * np.sin(a)], fc="none", ec=col, lw=lw))
        ax.add_patch(Circle((cx, cy), s * 0.3, fc="none", ec=col, lw=lw))
    elif kind == "database":
        ax.add_patch(Ellipse((cx, cy + s * 0.7), 1.8 * s, 0.6 * s, fc="none", ec=col, lw=lw))
        for y in (cy, cy - s * 0.7):
            ax.add_patch(matplotlib.patches.Arc((cx, y), 1.8 * s, 0.6 * s, theta1=180, theta2=360, ec=col, lw=lw))
        ax.plot([cx - 0.9 * s] * 2, [cy + s * 0.7, cy - s * 0.7], color=col, lw=lw)
        ax.plot([cx + 0.9 * s] * 2, [cy + s * 0.7, cy - s * 0.7], color=col, lw=lw)
    elif kind == "launch":
        ax.add_patch(Circle((cx, cy), s, fc="none", ec=col, lw=lw))
        ax.add_patch(Polygon([(cx - s * 0.3, cy + s * 0.45), (cx + s * 0.5, cy), (cx - s * 0.3, cy - s * 0.45)], fc=col, ec="none"))


def architecture():
    """Figure 4: system architecture. Every connector runs along right angles (elbow connectors)."""
    fig, ax = plt.subplots(figsize=(10, 7.6)); ax.set_xlim(0, 10); ax.set_ylim(0, 7.6); ax.axis("off")
    def band(x, y, w, h, label):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08", fc="none",
                                    ec=BK, lw=1.0))
        ax.text(x + 0.15, y + h - 0.25, label, fontsize=9.5, fontweight="bold", color=BK)
    snapping()
    def box(x, y, w, h, head, detail, ic, data=False, stack=False):
        """Icon, title and detail packed together; the box hugs them with the small padding."""
        r = fig.canvas.get_renderer()
        inv = ax.transData.inverted()
        cx, cy = x + w / 2, y + h / 2
        if stack:  # narrow boxes: icon above a centred title above the detail
            blk = globals()["stack"](ax, cx, cy, [(head, 11, True), (detail, 8.6, False)], gap=4)
            isz = 0.34
            shift = (isz + 0.06) / 2  # make room for the icon above, keep the whole block centred
            for t in ax.texts[-2:]:
                t.set_y(t.get_position()[1] - shift)
            blk = (blk[0], blk[1] - shift, blk[2], blk[3] - shift)
            icon(ax, ic, cx, blk[3] + 0.06 + isz / 2, BK)
            blk = (min(blk[0], cx - isz / 2), blk[1], max(blk[2], cx + isz / 2), blk[3] + 0.06 + isz)
        else:  # wide boxes: icon at the left of the title, detail centred below
            blk = globals()["stack"](ax, cx, cy, [(head, 11, True), (detail, 8.6, False)], gap=5)
            ht = ax.texts[-2]
            hb = ht.get_window_extent(r).transformed(inv)
            isz, ig = 0.34, 0.08
            row_w = isz + ig + (hb.x1 - hb.x0)
            left = cx - row_w / 2
            ht.set_ha("left"); ht.set_x(left + isz + ig)
            hy = (hb.y0 + hb.y1) / 2
            db = ax.texts[-1].get_window_extent(r).transformed(inv)
            lift = max(0.0, db.y1 + 0.06 - (hy - isz / 2))  # the icon is taller than the title: keep it clear of the detail
            ht.set_y(ht.get_position()[1] + lift); hy += lift
            icon(ax, ic, left + isz / 2, hy, BK)
            hb = ht.get_window_extent(r).transformed(inv)
            blk = (min(blk[0], left), blk[1], max(blk[2], hb.x1), max(blk[3], hy + isz / 2))
        fit_box(ax, blk, (x, y, x + w, y + h), slant=0.18 if data else 0.0, rs=0.1)
    def lab(x, y, t, ha="left"):
        ax.text(x, y, t, fontsize=8.6, color=BK, ha=ha, va="center", style="italic")
    ax.text(0.05, 7.4, "System architecture: local Python server and web report", fontsize=13, fontweight="bold", color=BK)
    band(0.05, 2.25, 2.6, 4.75, "USERS")
    band(3.0, 4.75, 6.95, 2.25, "WEB PAGE · report.html")
    band(3.0, 2.25, 6.95, 2.3, "LOCAL SERVER · serve.py")
    band(3.0, 0.05, 6.95, 2.0, "ML ENGINE · FILES")
    box(0.25, 4.85, 2.2, 1.65, "Health and water\noffices", "plan testing order", "person", stack=True)
    box(0.25, 2.45, 2.2, 1.65, "Researchers and\nstudents", "test clues and what-ifs", "person", stack=True)
    box(0.15, 0.3, 2.4, 1.55, "One-click launcher", "start_server.bat\nport check 8000 / 8010-19", "launch", stack=True)
    box(3.2, 4.95, 3.1, 1.55, "Report views (offline)", "overview · risk and error map\nhotspots · 74 countries · PH context\nmethod · results · model card", "browser")
    box(6.65, 4.95, 3.1, 1.55, "Lab views", "What if? (11 sliders)\nsaved predictions and CSV\nrun history and export · run settings", "sliders")
    box(3.2, 2.45, 3.1, 1.45, "HTTP router and guard", "localhost only · X-Requested-With\nGET /status /runs\nPOST /run /predict", "server")
    box(6.65, 2.45, 3.1, 1.45, "Checks and state", "run_settings.py · predict.py\nsaved_predictions.py\nruns.py · inline.py", "shield")
    box(3.2, 0.25, 3.1, 1.4, "ML and report pipeline", "well_risk_rf.py (forest, 2 tests,\ncalibration) · build_report.py", "gear")
    box(6.65, 0.25, 3.1, 1.4, "Data and saved files", "Eawag CSVs · PH studies\nmodel.joblib · results.json\nreport.html · runs/", "database", data=True)
    elbow(ax, [(2.45, 5.75), (3.2, 5.75)])                                   # offices -> report
    elbow(ax, [(2.45, 3.25), (2.8, 3.25), (2.8, 5.35), (3.2, 5.35)])         # researchers -> report
    elbow(ax, [(2.55, 1.0), (2.9, 1.0), (2.9, 2.8), (3.2, 2.8)])             # launcher -> router
    elbow(ax, [(5.7, 3.9), (5.7, 4.95)]); lab(5.6, 4.65, "serves the page", "right")
    elbow(ax, [(7.6, 4.95), (7.6, 3.9)]); elbow(ax, [(8.8, 3.9), (8.8, 4.95)]); lab(8.2, 4.65, "JSON", "center")
    elbow(ax, [(6.3, 3.35), (6.65, 3.35)]); elbow(ax, [(6.65, 2.9), (6.3, 2.9)])
    elbow(ax, [(5.7, 2.45), (5.7, 1.65)]); lab(5.6, 2.15, "new run", "right")
    elbow(ax, [(6.3, 0.95), (6.65, 0.95)])
    elbow(ax, [(7.6, 2.45), (7.6, 1.65)]); elbow(ax, [(8.8, 1.65), (8.8, 2.45)])
    save(fig, "fig04_architecture.png")


def example_tree(nodes):
    """One real decision tree, 3 questions deep, fitted on all places (the forest grows 100 deeper ones)."""
    leaves = []
    def walk(i, d):
        if nodes[i]["l"] < 0:
            leaves.append(i); return
        walk(nodes[i]["l"], d + 1); walk(nodes[i]["r"], d + 1)
    walk(0, 0)
    pos, depth = {}, {}
    def place(i, d):
        depth[i] = d
        if nodes[i]["l"] < 0:
            pos[i] = leaves.index(i) * 1.55 + 0.78
        else:
            place(nodes[i]["l"], d + 1); place(nodes[i]["r"], d + 1)
            pos[i] = (pos[nodes[i]["l"]] + pos[nodes[i]["r"]]) / 2
        return pos[i]
    place(0, 0)
    dmax = max(depth.values())
    W = len(leaves) * 1.55
    top = 1.75 * dmax + 0.15 + 0.95
    fig, ax = plt.subplots(figsize=(W * 1.0, top + 0.75))
    ax.set_xlim(0, W); ax.set_ylim(-0.1, top + 0.6); ax.axis("off")
    yof = lambda d: 1.75 * (dmax - d) + 0.15
    snapping()
    unit = {"twi": "", "aridity": "", "temp": " °C", "clay_topsoil": "%", "fluvisols": "%", "pH_subsoil": "",
            "aet": " mm", "pet": " mm", "precip": " mm", "sand_subsoil": "%", "alpha_Priestley_Taylor": "%"}
    for i, nd in enumerate(nodes):
        if i not in pos:
            continue
        x, y, leaf = pos[i], yof(depth[i]), nd["l"] < 0
        w, h = (1.38, 0.95) if leaf else (2.85, 0.95)
        old = (x - w / 2, y, x + w / 2, y + h)
        if leaf:
            blk = stack(ax, x, y + h / 2, [(f"{nd['unsafe']:.0%} unsafe", 10.5, True), (f"{nd['n']:,} places", 8.8, False)])
            fit_box(ax, blk, old, lw=1.8, rs=0.06)
        else:
            t = nd["t"] / 10 if nd["f"] == "pH_subsoil" else nd["t"]
            tv = f"{t:,.0f}" if t >= 100 else f"{t:.3g}"
            q = f"{PLAIN.get(nd['f'], nd['f']).split(' (')[0]} ≤ {tv}{unit.get(nd['f'], '')}?"
            if nd["f"] == "pH_subsoil":
                q = f"Deep-soil pH ≤ {t:.1f}?"
            blk = stack(ax, x, y + h / 2, [(q, 9.6, True), (f"{nd['n']:,} places · {nd['unsafe']:.0%} unsafe", 8.6, False)])
            fit_box(ax, blk, old, lw=1.8, rs=0.06)
            for c, word in ((nd["l"], "yes"), (nd["r"], "no")):
                cx, cy = pos[c], yof(depth[c]) + 0.95
                mid = (y + cy) / 2
                elbow(ax, [(x, y), (x, mid), (cx, mid), (cx, cy)], r=0.1, lw=1.4, color=BK)
                ax.text((x + cx) / 2, mid + 0.09, word, ha="center", fontsize=8.8, color=BK, style="italic")
    ax.text(0, top + 0.35, "One real decision tree from our data (3 questions deep)",
            fontsize=13, fontweight="bold", color=BK)
    save(fig, "fig_tree_example.png")


def class_balance(cb, m):
    """Class distribution: overall counts, and the unsafe share in each region-test round."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw=dict(width_ratios=[1, 1.25], wspace=0.35))
    n = cb["safe"] + cb["unsafe"]
    bars = a1.bar(["Safe\n(10 µg/L or less)", "Unsafe\n(over 10 µg/L)"], [cb["safe"], cb["unsafe"]],
                  color=[ORANGE, BLUE], width=0.6)
    for b, v in zip(bars, (cb["safe"], cb["unsafe"])):
        a1.text(b.get_x() + b.get_width() / 2, v + n * 0.012, f"{v:,}\n({v / n:.1%})", ha="center", fontsize=10.5)
    a1.set_ylim(0, cb["safe"] * 1.22); a1.set_ylabel("Places")
    a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
    a1.yaxis.grid(True, color="#eeeeee"); a1.set_axisbelow(True); a1.tick_params(axis="x", colors=INK, labelsize=10.5)
    a1.set_title("A. About 4 safe places for every unsafe one", fontsize=11.5, fontweight="bold", loc="left")
    sh = [r[2] for r in cb["rounds"]]
    bars = a2.bar([f"Round {i + 1}\n{r[1]:,} unsafe" for i, r in enumerate(cb["rounds"])], sh, color=GRAY, width=0.6)
    for b, r in zip(bars, cb["rounds"]):
        a2.text(b.get_x() + b.get_width() / 2, r[2] - 0.012, f"{r[2]:.0%}", ha="center", va="top", fontsize=10.5,
                color="white", fontweight="bold")
    a2.axhline(m["positive_rate"], ls="--", color=INK, lw=1.2)
    a2.text(-0.45, max(sh) * 1.22, f"dashed line: all places, {m['positive_rate']:.1%}", ha="left", fontsize=9.5, color=MUTED)
    a2.set_ylim(0, max(sh) * 1.35); a2.set_ylabel("Share unsafe in the held-out regions")
    a2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a2.yaxis.grid(True, color="#eeeeee"); a2.set_axisbelow(True); a2.tick_params(axis="x", colors=INK, labelsize=8.8)
    a2.set_title("B. Unsafe share in each region-test round", fontsize=11.5, fontweight="bold", loc="left")
    save(fig, "fig_class_balance.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    r = json.load(open(RESULTS, encoding="utf-8"))
    m = r["meta"]
    ranked = pd.read_csv(os.path.join(ROOT, "outputs", "ranked_wells.csv"), usecols=["risk_score", "above_threshold"])
    y, p = ranked["above_threshold"].values, ranked["risk_score"].values
    cut = m["best_f1_cutoff"]
    n, pos_n = m["rows"], int(y.sum())

    # Figure 1: data preparation
    flow("fig01_preparation.png", [
        ("Read the file", f"{m['rows_raw']:,} places\n15 broken lines skipped"),
        ("Remove gaps", f"{m['rows_raw'] - n} places with missing\nvalues removed → {n:,} left"),
        ("Label each place", f"over {m['threshold']:g} ug/L = 1 unsafe ({pos_n:,})\n"
                             f"{m['threshold']:g} or less = 0 safe ({n - pos_n:,})".replace("ug", "µg")),
        ("Pick 11 clues", "climate, water balance,\nground and soil"),
        ("Make 100 regions", "group nearby places\n(location is never a clue)"),
    ], "Getting the data ready", rows=2)

    # Figure 2: how the forest scores one place (elbow connectors: one trunk line splits to every tree)
    fig, ax = plt.subplots(figsize=(10, 5.4)); ax.set_xlim(0, 10); ax.set_ylim(0, 5.9); ax.axis("off")
    snapping()
    def box(x, y, w, h, text, size=10.5):
        blk = stack(ax, x + w / 2, y + h / 2, [(text, size, False)])
        fit_box(ax, blk, (x, y, x + w, y + h))
    box(2.5, 4.6, 5, 0.8, "One place: its 11 clues\n(rainfall, wet ground, river soils ...)")
    trees = [(0.2, "Tree 1"), (2.6, "Tree 2"), (5.4, "Tree 3"), (7.8, "Tree 100")]
    for x, t in trees:
        box(x, 2.75, 2.0, 0.95, f"{t}\nown random sample\nasks yes/no questions", size=9.5)
        elbow(ax, [(5, 4.6), (5, 4.15), (x + 1.0, 4.15), (x + 1.0, 3.7)] if abs(x + 1 - 5) > 0.05 else [(5, 4.6), (5, 3.7)])
        elbow(ax, [(x + 1.0, 2.75), (x + 1.0, 2.4), (5, 2.4), (5, 2.05)], head=False)
    elbow(ax, [(5, 2.4), (5, 2.05)])
    ax.text(5.0, 3.2, ". . .", ha="center", fontsize=16, color=BK)
    box(2.5, 1.25, 5, 0.8, "Average of the 100 tree scores = risk score (0 to 1)")
    box(0.3, 0.05, 4.4, 0.8, f"Score at or above {cut:g}?\nPut the place on the 'test first' list", size=9.5)
    box(5.3, 0.05, 4.4, 0.8, "Calibration curve turns the score\ninto a chance (for example 0.50 → 24%)", size=9.5)
    elbow(ax, [(5, 1.25), (5, 1.05), (2.5, 1.05), (2.5, 0.85)]); elbow(ax, [(5, 1.25), (5, 1.05), (7.5, 1.05), (7.5, 0.85)])
    ax.text(0, 5.75, "How the Random Forest scores one place", fontsize=13, fontweight="bold", color=BK)
    save(fig, "fig02_forest.png")

    architecture()
    tree = r.get("example_tree")
    if not tree:  # runs before the example tree existed: the tree is fitted on all places with seed 0, so the last run's matches
        tree = json.load(open(os.path.join(ROOT, "outputs", "results.json"), encoding="utf-8")).get("example_tree")
    if tree:
        example_tree(tree)
    if r.get("class_balance"):
        class_balance(r["class_balance"], m)

    # Figure 3: development workflow
    flow("fig03_workflow.png", [
        ("Collect", "Eawag data set\n+ 2 Philippine studies"),
        ("Clean and label", f"{n:,} places kept\n{m['positive_rate']:.1%} unsafe"),
        ("Make regions", f"{m['blocks']} regions,\n{m['repeats']} different layouts"),
        ("Test twice", "A: random rows\nB: whole unseen regions"),
        ("Measure", "score, hit rate, errors,\nsimpler models"),
        ("Save and show", "final model, ranked list,\nweb report"),
    ], "From raw data to the finished tool", rows=2)

    # Figure 5: per-class precision, recall, F1 at the cutoff
    tp = int(((p >= cut) & (y == 1)).sum()); fp = int(((p >= cut) & (y == 0)).sum())
    fn = int(((p < cut) & (y == 1)).sum()); tn = int(((p < cut) & (y == 0)).sum())
    if CONFUSION:
        tp, fn, fp, tn = CONFUSION
        assert tp + fn == pos_n and tp + fn + fp + tn == n, "the four counts do not add up to this data set"
    pu, ru = tp / (tp + fp), tp / (tp + fn); fu = 2 * pu * ru / (pu + ru)
    ps, rs = tn / (tn + fn), tn / (tn + fp); fs = 2 * ps * rs / (ps + rs)
    fig, ax = plt.subplots(figsize=(7.5, 4))
    names = ["Precision", "Recall", "F1-score"]
    xs = range(3)
    for off, vals, col, lab in ((-0.19, (pu, ru, fu), BLUE, "Unsafe (over 10 µg/L)"),
                                (0.19, (ps, rs, fs), ORANGE, "Safe (10 µg/L or less)")):
        bars = ax.bar([x + off for x in xs], vals, 0.36, color=col, label=lab, edgecolor="white", linewidth=2)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.2f}", ha="center", fontsize=10.5)
    ax.set_xticks(list(xs)); ax.set_xticklabels(names, fontsize=11.5, color=INK)
    ax.set_ylim(0, 1.05); ax.set_ylabel("Score (1.0 = perfect)")
    ax.yaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    ax.set_title(f"Results on unseen regions, cutoff {cut:g}", fontsize=12.5, fontweight="bold", loc="left")
    save(fig, "fig05_class_metrics.png")

    # Figure 6: confusion matrix
    fig, ax = plt.subplots(figsize=(6.4, 4.6)); ax.set_xlim(0, 2); ax.set_ylim(0, 2); ax.axis("off")
    cells = [(0, 1, tp, "Unsafe and flagged", "correct", BLUE), (1, 1, fn, "Unsafe but missed", "error", "white"),
             (0, 0, fp, "Safe but flagged", "error", "white"), (1, 0, tn, "Safe and not flagged", "correct", ORANGE)]
    for cx, cy, v, lab, kind, fc in cells:
        ax.add_patch(plt.Rectangle((cx + 0.03, cy + 0.03), 0.94, 0.94, fc=fc, ec=INK, lw=1.5))
        col = "white" if fc != "white" else INK
        ax.text(cx + 0.5, cy + 0.58, f"{v:,}", ha="center", fontsize=20, fontweight="bold", color=col)
        ax.text(cx + 0.5, cy + 0.32, f"{lab}\n({kind})", ha="center", va="center", fontsize=10, color=col)
    ax.text(0.5, 2.06, "Model says: test first", ha="center", fontsize=10.5, color=MUTED)
    ax.text(1.5, 2.06, "Model says: lower risk", ha="center", fontsize=10.5, color=MUTED)
    ax.text(-0.06, 1.5, "Really\nunsafe", ha="right", va="center", fontsize=10.5, color=MUTED)
    ax.text(-0.06, 0.5, "Really\nsafe", ha="right", va="center", fontsize=10.5, color=MUTED)
    ax.set_title(f"Confusion matrix, {n:,} places, cutoff {cut:g}", fontsize=12.5, fontweight="bold", pad=24)
    save(fig, "fig06_confusion.png")

    # Figure 7: the two tests
    met = {row[0]: row for row in r["metrics"]}
    labels = ["ROC-AUC\n(ranking skill)", "Hit rate in\nriskiest 10%"]
    a_vals = [met["ROC-AUC"][1], met["Precision @ top 10%"][1]]
    b_vals = [met["ROC-AUC"][2], met["Precision @ top 10%"][2]]
    base = [0.5, m["positive_rate"]]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for off, vals, col, lab in ((-0.19, a_vals, GRAY, "Test A: random rows (too easy)"),
                                (0.19, b_vals, BLUE, "Test B: unseen regions (honest)")):
        bars = ax.bar([x + off for x in range(2)], vals, 0.36, color=col, label=lab, edgecolor="white", linewidth=2)
        for bb, v in zip(bars, vals):
            ax.text(bb.get_x() + bb.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", fontsize=10.5)
    for x, v in enumerate(base):
        ax.plot([x - 0.42, x + 0.42], [v, v], ls="--", color=INK, lw=1.3)
        ax.text(x + 0.44, v, f"random\npicking\n{v:.2f}", va="center", fontsize=9, color=MUTED)
    ax.set_xticks(range(2)); ax.set_xticklabels(labels, fontsize=11, color=INK); ax.set_xlim(-0.6, 1.85)
    ax.set_ylim(0, 1.0); ax.yaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.17), ncol=2, fontsize=10)
    ax.set_title("Same model, same data, two tests", fontsize=12.5, fontweight="bold", loc="left")
    save(fig, "fig07_two_tests.png")

    # Figure 8: testing budget
    bud = r["budget"]
    share = [b[0] for b in bud]; found = [b[2] for b in bud]; rnd = [b[3] for b in bud]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.plot(share, found, color=BLUE, lw=2.5, label="Test in the model's order")
    ax.plot(share, rnd, color=INK, lw=1.5, ls="--", label="Test places at random")
    ten = bud[2]
    ax.plot([ten[0]] * 2, [ten[3], ten[2]], color=MUTED, lw=1)
    ax.scatter([ten[0]] * 2, [ten[2], ten[3]], s=45, color=[BLUE, INK], zorder=3, edgecolor="white", linewidth=1.5)
    ax.annotate(f"Test 10% ({ten[1]:,} places):\n{ten[2]:,} unsafe found vs {ten[3]:,}",
                (ten[0], ten[2]), (3, pos_n * 0.85), fontsize=10,
                arrowprops=dict(arrowstyle="-", color=MUTED))
    ax.set_xlabel("Share of places tested (%)"); ax.set_ylabel("Unsafe places found")
    ax.set_xlim(0, 100); ax.set_ylim(0, pos_n * 1.08)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("How many unsafe places a testing budget finds", fontsize=12.5, fontweight="bold", loc="left")
    save(fig, "fig08_budget.png")

    # Figure 9: model comparison
    bl = r["baselines"][::-1]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    cols = [BLUE if row[0] == "Random forest" else GRAY for row in bl]
    bars = ax.barh([row[0].capitalize() for row in bl], [row[1] for row in bl], color=cols, height=0.6)
    for bb, row in zip(bars, bl):
        ax.text(row[1] + 0.01, bb.get_y() + bb.get_height() / 2, f"{row[1]:.3f}", va="center", fontsize=10.5)
    ax.set_xlim(0, 0.85); ax.set_xlabel("ROC-AUC on the same unseen regions (0.5 = coin toss)")
    ax.tick_params(axis="y", colors=INK, labelsize=11)
    ax.xaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
    ax.set_title("Random Forest against simpler methods", fontsize=12.5, fontweight="bold", loc="left")
    save(fig, "fig09_models.png")

    # Figure 10: clue importance
    imp = r["importance"][::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    cols = [BLUE if i >= len(imp) - 2 else GRAY for i in range(len(imp))]
    bars = ax.barh([PLAIN.get(k, k) for k, _ in imp], [v * 100 for _, v in imp], color=cols, height=0.65)
    for bb, (_, v) in zip(bars, imp):
        ax.text(v * 100 + 0.2, bb.get_y() + bb.get_height() / 2, f"{v * 100:.1f}%", va="center", fontsize=10)
    ax.set_xlim(0, 19); ax.set_xlabel("Importance (all 11 clues add up to 100%)")
    ax.tick_params(axis="y", colors=INK, labelsize=10.5)
    ax.xaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
    ax.set_title("Which clues the model used most", fontsize=12.5, fontweight="bold", loc="left")
    save(fig, "fig10_importance.png")

    print(f"confusion at {cut}: TP {tp} FN {fn} FP {fp} TN {tn}")


if __name__ == "__main__":
    import sys
    if "--diagrams" in sys.argv:  # only the flow charts, architecture and tree (leave the data charts as they are)
        ONLY = DIAGRAMS
    if "--confusion" in sys.argv:
        CONFUSION = [int(v) for v in sys.argv[sys.argv.index("--confusion") + 1].split(",")]
        ONLY = {"fig06_confusion.png"}
    if "--results" in sys.argv:
        RESULTS = sys.argv[sys.argv.index("--results") + 1]
    main()
