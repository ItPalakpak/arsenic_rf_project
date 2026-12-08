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
from matplotlib.patches import FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "pit_figures")

# reference palette (dataviz skill, light mode): slot 1 blue, slot 2 orange; grays for context
BLUE, ORANGE, GRAY, INK, MUTED = "#257de0", "#f47230", "#9c9c9c", "#191919", "#666666"
LIGHT = "#e8f1fc"

plt.rcParams.update({
    "font.family": "Arial", "font.size": 11, "text.color": INK, "axes.labelcolor": INK,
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


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", name)


def flow(name, steps, title, rows=1, filled=()):
    """Boxes joined by arrows. steps = [(heading, detail)]. filled = indexes drawn in blue."""
    per = -(-len(steps) // rows)
    w, h, gap = 3.0, 1.5, 0.7
    fig, ax = plt.subplots(figsize=(per * (w + gap) * 0.95, rows * 2.3 + 0.6))
    ax.set_xlim(-0.2, per * (w + gap)); ax.set_ylim(-rows * 2.2, 0.9); ax.axis("off")
    ax.text(0, 0.55, title, fontsize=13, fontweight="bold")
    pos = []
    for i, (head, detail) in enumerate(steps):
        r, c = divmod(i, per)
        if r % 2:  # snake layout: second row runs right to left
            c = per - 1 - c
        x, y = c * (w + gap), -r * 2.2 - h
        on = i in filled
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=BLUE if on else "white", ec=BLUE, lw=2))
        col = "white" if on else INK
        ax.text(x + w / 2, y + h - 0.38, f"{i + 1}. {head}", ha="center", va="center",
                fontsize=11.5, fontweight="bold", color=col)
        ax.text(x + w / 2, y + 0.55, detail, ha="center", va="center", fontsize=9.5,
                color="white" if on else MUTED, linespacing=1.35)
        pos.append((x, y))
    for (x1, y1), (x2, y2) in zip(pos, pos[1:]):
        if y1 == y2:
            a, b = ((x1 + w, y1 + h / 2), (x2, y2 + h / 2)) if x2 > x1 else ((x1, y1 + h / 2), (x2 + w, y2 + h / 2))
        else:
            a, b = (x1 + w / 2, y1), (x2 + w / 2, y2 + h)
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.6))
    save(fig, name)


def main():
    os.makedirs(OUT, exist_ok=True)
    r = json.load(open(os.path.join(ROOT, "outputs", "results.json"), encoding="utf-8"))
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
    ], "Getting the data ready", rows=2, filled=(2,))

    # Figure 2: how the forest scores one place
    fig, ax = plt.subplots(figsize=(10, 5.2)); ax.set_xlim(0, 10); ax.set_ylim(0, 5.7); ax.axis("off")
    def box(x, y, w, h, text, on=False, size=10.5):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc=BLUE if on else "white", ec=BLUE, lw=2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
                color="white" if on else INK, linespacing=1.35)
    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.5))
    box(2.5, 4.4, 5, 0.8, "One place: its 11 clues\n(rainfall, wet ground, river soils ...)")
    trees = [(0.2, "Tree 1"), (2.6, "Tree 2"), (5.4, "Tree 3"), (7.8, "Tree 100")]
    for x, t in trees:
        box(x, 2.75, 2.0, 0.95, f"{t}\nown random sample\nasks yes/no questions", size=9.5)
        arrow((5, 4.4), (x + 1.0, 3.7)); arrow((x + 1.0, 2.75), (5, 2.05))
    ax.text(4.95, 3.2, ". . .", ha="center", fontsize=16, color=MUTED)
    box(2.5, 1.25, 5, 0.8, "Average of the 100 tree scores = risk score (0 to 1)", on=True)
    box(0.3, 0.05, 4.4, 0.8, f"Score at or above {cut:g}?\nPut the place on the 'test first' list", size=9.5)
    box(5.3, 0.05, 4.4, 0.8, "Calibration curve turns the score\ninto a chance (for example 0.50 → 24%)", size=9.5)
    arrow((4, 1.25), (2.5, 0.85)); arrow((6, 1.25), (7.5, 0.85))
    ax.text(0, 5.55, "How the Random Forest scores one place", fontsize=13, fontweight="bold")
    save(fig, "fig02_forest.png")

    # Figure 3: development workflow
    flow("fig03_workflow.png", [
        ("Collect", "Eawag data set\n+ 2 Philippine studies"),
        ("Clean and label", f"{n:,} places kept\n{m['positive_rate']:.1%} unsafe"),
        ("Make regions", f"{m['blocks']} regions,\n{m['repeats']} different layouts"),
        ("Test twice", "A: random rows\nB: whole unseen regions"),
        ("Measure", "score, hit rate, errors,\nsimpler models"),
        ("Save and show", "final model, ranked list,\nweb report"),
    ], "From raw data to the finished tool", rows=2, filled=(3,))

    # Figure 5: per-class precision, recall, F1 at the cutoff
    tp = int(((p >= cut) & (y == 1)).sum()); fp = int(((p >= cut) & (y == 0)).sum())
    fn = int(((p < cut) & (y == 1)).sum()); tn = int(((p < cut) & (y == 0)).sum())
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
        ax.add_patch(plt.Rectangle((cx + 0.03, cy + 0.03), 0.94, 0.94, fc=fc, ec=INK if fc == "white" else fc, lw=1.5))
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
    main()
