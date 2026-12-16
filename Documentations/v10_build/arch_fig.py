"""Figure 6: system architecture in the icon style rex picked (Dec 2026)."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (FancyBboxPatch, Circle, Rectangle, Polygon,
                                Ellipse, Wedge, FancyArrowPatch)

NAVY = "#14284b"; INK = "#1b1b1b"; PANEL = "#eef4fb"; PANEL_EDGE = "#7f9cc4"
BLUE = "#3a7bd5"; BLUE_D = "#1f4f99"; BLUE_L = "#cfe0f7"; SKIN = "#f3c9a1"
HAIR = "#2b2118"; GREEN = "#2f8f4e"; RED = "#c8453a"; PURPLE = "#7d5bd6"
YEL = "#f2b33d"; GREY = "#9aa6b2"
FS = 1.3
plt.rcParams["font.family"] = ["Arial", "Liberation Sans", "DejaVu Sans"]
import logging; logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

W, H = 160, 104
fig = plt.figure(figsize=(16, 10.4), dpi=200)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(-3, H)
ax.set_aspect("equal"); ax.axis("off")

def rbox(x, y, w, h, fc, ec, lw=1.4, r=1.6, ls="-", z=1):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))

def pill(cx, cy, text, fs=11.5, w=None):
    w = (w * FS) if w else len(text) * 0.95 * FS + 5
    rbox(cx - w / 2, cy - 2.2, w, 4.4, NAVY, NAVY, r=1.2, z=5)
    ax.text(cx, cy, text, color="white", fontsize=(fs)*FS, weight="bold",
            ha="center", va="center", zorder=6)

def note(cx, cy, text, fs=9.6):
    ax.text(cx, cy, text, color=INK, fontsize=(fs)*FS, ha="center", va="top",
            linespacing=1.25, zorder=6)

def arrow(pts, both=False, lw=1.8):
    """Orthogonal polyline arrow through pts (list of (x,y))."""
    for i in range(len(pts) - 1):
        last = i == len(pts) - 2; first = i == 0
        style = "-"
        if last and both and first: style = "<|-|>"
        elif last: style = "-|>"
        elif first and both: style = "<|-"
        ax.add_patch(FancyArrowPatch(pts[i], pts[i + 1], arrowstyle=style,
                     mutation_scale=16, lw=lw, color=INK, zorder=3,
                     shrinkA=0, shrinkB=0, capstyle="round", joinstyle="round"))

# ---------- icons ----------
def person(cx, cy, s=1.0, shirt=BLUE, laptop=True, glasses=False):
    ax.add_patch(Wedge((cx, cy - 2.6 * s), 4.0 * s, 0, 180, fc=shirt, ec=NAVY, lw=1, zorder=4))
    ax.add_patch(Circle((cx, cy + 1.2 * s), 2.1 * s, fc=SKIN, ec=NAVY, lw=1, zorder=5))
    ax.add_patch(Wedge((cx, cy + 1.5 * s), 2.25 * s, 15, 165, fc=HAIR, ec=HAIR, zorder=6))
    if glasses:
        for dx in (-0.8, 0.8):
            ax.add_patch(Circle((cx + dx * s, cy + 1.0 * s), 0.55 * s, fc="none", ec=NAVY, lw=1, zorder=7))
    if laptop:
        ax.add_patch(Polygon([(cx - 3.2 * s, cy - 2.6 * s), (cx + 3.2 * s, cy - 2.6 * s),
                              (cx + 2.4 * s, cy + 0.2 * s - 1.3 * s), (cx - 2.4 * s, cy - 1.1 * s)],
                             closed=True, fc=GREY, ec=NAVY, lw=1, zorder=7))
        ax.add_patch(Circle((cx, cy - 1.85 * s), 0.3 * s, fc="white", zorder=8))

def laptop(cx, cy, s=1.0):
    rbox(cx - 5.5 * s, cy - 1.5 * s, 11 * s, 7.2 * s, NAVY, NAVY, r=0.6, z=4)
    rbox(cx - 4.9 * s, cy - 0.9 * s, 9.8 * s, 6.0 * s, BLUE, BLUE, r=0.2, z=5)
    ax.add_patch(Polygon([(cx - 4.0 * s, cy + 4.6 * s), (cx + 1.0 * s, cy + 4.6 * s), (cx - 4.0 * s, cy + 1.0 * s)],
                         fc="#6ea3ea", ec="none", zorder=6))
    ax.add_patch(Polygon([(cx - 7 * s, cy - 2.8 * s), (cx + 7 * s, cy - 2.8 * s), (cx + 5.8 * s, cy - 1.5 * s),
                          (cx - 5.8 * s, cy - 1.5 * s)], fc="#c3ccd6", ec=NAVY, lw=1, zorder=4))

def phone(cx, cy, s=1.0):
    rbox(cx - 2.6 * s, cy - 4.4 * s, 5.2 * s, 8.8 * s, NAVY, NAVY, r=0.9, z=4)
    rbox(cx - 2.1 * s, cy - 3.6 * s, 4.2 * s, 7.4 * s, BLUE, BLUE, r=0.3, z=5)
    ax.add_patch(Polygon([(cx - 1.6 * s, cy + 3.2 * s), (cx + 0.4 * s, cy + 3.2 * s), (cx - 1.6 * s, cy + 0.4 * s)],
                         fc="#6ea3ea", ec="none", zorder=6))

def database(cx, cy, s=1.0):
    for i, yy in enumerate((cy - 2.6 * s, cy, cy + 2.6 * s)):
        ax.add_patch(Rectangle((cx - 3.2 * s, yy - 1.3 * s), 6.4 * s, 2.6 * s, fc=BLUE_D if i % 2 == 0 else BLUE,
                               ec=NAVY, lw=1, zorder=4 + i))
        ax.add_patch(Ellipse((cx, yy - 1.3 * s), 6.4 * s, 1.6 * s, fc=BLUE_D if i % 2 == 0 else BLUE, ec=NAVY, lw=1, zorder=4 + i))
    ax.add_patch(Ellipse((cx, cy + 3.9 * s), 6.4 * s, 1.6 * s, fc="#6ea3ea", ec=NAVY, lw=1, zorder=8))

def shield(cx, cy, s=1.0):
    ax.add_patch(Polygon([(cx, cy + 3.6 * s), (cx + 3.2 * s, cy + 2.4 * s), (cx + 2.8 * s, cy - 1.2 * s),
                          (cx, cy - 3.6 * s), (cx - 2.8 * s, cy - 1.2 * s), (cx - 3.2 * s, cy + 2.4 * s)],
                         fc=GREEN, ec=NAVY, lw=1, zorder=4))
    ax.plot([cx - 1.4 * s, cx - 0.3 * s, cx + 1.6 * s], [cy + 0.1 * s, cy - 1.1 * s, cy + 1.4 * s],
            color="white", lw=2.6, solid_capstyle="round", zorder=5)

def tree(cx, cy, s=1.0):
    nodes = [(cx, cy + 3.0 * s), (cx - 2.6 * s, cy), (cx + 2.6 * s, cy),
             (cx - 3.9 * s, cy - 3.0 * s), (cx - 1.3 * s, cy - 3.0 * s), (cx + 1.3 * s, cy - 3.0 * s), (cx + 3.9 * s, cy - 3.0 * s)]
    for a, b in ((0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)):
        ax.plot([nodes[a][0], nodes[b][0]], [nodes[a][1], nodes[b][1]], color=NAVY, lw=1.2, zorder=4)
    cols = [YEL, YEL, YEL, GREEN, RED, GREEN, RED]
    for (x, y), c in zip(nodes, cols):
        ax.add_patch(Circle((x, y), 0.95 * s, fc=c, ec=NAVY, lw=1, zorder=5))

def server(cx, cy, s=1.0):
    for i in range(3):
        y = cy - 3.6 * s + i * 2.5 * s
        rbox(cx - 4 * s, y, 8 * s, 2.1 * s, NAVY, NAVY, r=0.4, z=4)
        for k in range(3):
            ax.add_patch(Circle((cx - 2.8 * s + k * 0.9 * s, y + 1.05 * s), 0.3 * s, fc=[GREEN, YEL, "#6ea3ea"][k], zorder=5))
        ax.plot([cx + 0.2 * s, cx + 3.0 * s], [y + 1.05 * s] * 2, color="#6ea3ea", lw=1.6, zorder=5)

def browser(cx, cy, s=1.0):
    rbox(cx - 6.5 * s, cy - 4.4 * s, 13 * s, 8.8 * s, "white", NAVY, lw=1.2, r=0.7, z=4)
    ax.add_patch(Rectangle((cx - 6.5 * s, cy + 2.8 * s), 13 * s, 1.6 * s, fc=BLUE, ec=NAVY, lw=1.2, zorder=5))
    for k in range(3):
        ax.add_patch(Circle((cx - 5.6 * s + k * 0.9 * s, cy + 3.6 * s), 0.3 * s, fc="white", zorder=6))
    ramp = ["#efe4c4", "#e8b860", "#d9772f", "#b23a22", "#6e1424"]
    import itertools
    pattern = [0, 1, 2, 1, 0, 1, 3, 4, 2, 1, 2, 4, 3, 1, 0, 0, 1, 2, 1, 0]
    for n, (r, c) in enumerate(itertools.product(range(4), range(5))):
        ax.add_patch(Rectangle((cx - 5.6 * s + c * 1.15 * s, cy - 3.6 * s + r * 1.45 * s), 1.05 * s, 1.35 * s,
                               fc=ramp[pattern[n]], ec="white", lw=0.5, zorder=6))
    for k in range(4):
        ax.plot([cx + 0.6 * s, cx + 5.6 * s - (k % 2) * 1.5 * s], [cy + 1.7 * s - k * 1.4 * s] * 2,
                color=GREY, lw=2.2, solid_capstyle="round", zorder=6)

def doc_icon(cx, cy, label, color, s=1.0):
    ax.add_patch(Polygon([(cx - 2.6 * s, cy - 3.4 * s), (cx + 2.6 * s, cy - 3.4 * s), (cx + 2.6 * s, cy + 2.2 * s),
                          (cx + 1.4 * s, cy + 3.4 * s), (cx - 2.6 * s, cy + 3.4 * s)], fc="white", ec=NAVY, lw=1.2, zorder=4))
    rbox(cx - 3.4 * s, cy - 2.2 * s, 6.8 * s, 2.6 * s, color, color, r=0.4, z=5)
    ax.text(cx, cy - 0.9 * s, label, color="white", fontsize=(9.5 * s)*FS, weight="bold", ha="center", va="center", zorder=6)

def play(cx, cy, s=1.0):
    ax.add_patch(Circle((cx, cy), 3.2 * s, fc=GREEN, ec=NAVY, lw=1, zorder=4))
    ax.add_patch(Polygon([(cx - 1.0 * s, cy - 1.7 * s), (cx - 1.0 * s, cy + 1.7 * s), (cx + 1.8 * s, cy)], fc="white", zorder=5))

# ---------- layout ----------
UX = 50
person(UX, 95, shirt=BLUE); pill(UX, 87.6, "Health / Water Office")
note(UX, 85.2, "View the risk map and ranked\nareas, plan the testing order")
person(UX, 67, shirt=PURPLE, laptop=True); pill(UX, 59.6, "Researcher / Student")
note(UX, 57.2, "Run experiments, compare runs,\ntry What if? values")
person(UX, 33, shirt=GREEN, glasses=True); pill(UX, 25.6, "Maintainer")
note(UX, 23.2, "Start the server, add data,\nretrain and rebuild the report")

rbox(4, 30, 30, 58, "white", NAVY, lw=1.6, ls=(0, (5, 3)), r=2.5)
pill(19, 88, "User Devices")
laptop(19, 72, s=1.05); ax.text(19, 65.6, "Laptop / Desktop\n(web browser)", ha="center", va="top", fontsize=(10.5)*FS, weight="bold", color=INK)
phone(19, 49); ax.text(19, 43.2, "Phone / Tablet\n(offline report only)", ha="center", va="top", fontsize=(10.5)*FS, weight="bold", color=INK)

rbox(66, 70, 90, 29, PANEL, PANEL_EDGE, lw=1.6, r=2.5)
pill(111, 99, "System Services")
database(80, 88); ax.text(80, 80.6, "Data Files", ha="center", va="top", fontsize=(11)*FS, weight="bold")
note(80, 78.0, "Eawag CSVs (56,101 places),\nPhilippine studies", fs=9.2)
shield(111, 88); ax.text(111, 80.6, "Checks and State", ha="center", va="top", fontsize=(11)*FS, weight="bold")
note(111, 78.0, "run_settings · predict\nsaved_predictions · runs", fs=9.2)
tree(142, 88); ax.text(142, 80.6, "Random Forest Model", ha="center", va="top", fontsize=(11)*FS, weight="bold")
note(142, 78.0, "well_risk_rf.py: 100 trees,\nregion test, calibration", fs=9.2)

server(96, 44, s=1.15)
pill(96, 36.0, "Local Server (serve.py)", w=26)
note(96, 33.4, "this computer only", fs=9.4)

browser(140, 47, s=1.1)
pill(140, 38.6, "Web Application", w=21)
note(140, 36.0, "report.html: Report (works offline)\nand Lab (needs the server)", fs=9.4)

doc_icon(132, 18, "CSV", GREEN); doc_icon(146, 18, "PDF", RED)
pill(139, 10.2, "Exports", w=13)
note(139, 7.6, "Run history, comparisons, saved\npredictions: CSV (Excel) and PDF", fs=9.4)

play(96, 18)
pill(96, 10.2, "start_server.bat", w=20)
note(96, 7.6, "One click starts the server\nand opens the page", fs=9.4)

arrow([(UX - 4.5, 95), (19, 95), (19, 90.2)])
arrow([(UX - 4.5, 67), (34.4, 67)])
arrow([(UX + 4.5, 33), (UX + 17, 33), (UX + 17, 18), (92.4, 18)])
arrow([(96, 21.4), (96, 30.2)])
arrow([(34.4, 46), (86.4, 46)], both=True)
arrow([(96, 49.6), (96, 69.6)], both=True)
arrow([(105.6, 46), (124.9, 46)], both=True)
arrow([(140, 29.8), (140, 22.6)])
ax.text(97.2, 59, "train, score,\nsave runs", fontsize=(9)*FS, style="italic", va="center", color=INK)
ax.text(115, 47.4, "page + JSON", fontsize=(9)*FS, style="italic", ha="center", color=INK)
ax.text(60, 47.4, "opens the page", fontsize=(9)*FS, style="italic", ha="center", color=INK)
arrow([(UX + 4.5, 95), (UX + 10, 95), (UX + 10, 102), (158, 102), (158, 47), (152.0, 47)])

rbox(28, -2.6, 104, 4.4, "#e3edf9", PANEL_EDGE, lw=1.2, r=2.0)
ax.text(80, -0.4, "System Architecture of the Groundwater Arsenic Risk Prediction and Testing Triage System",
        ha="center", va="center", fontsize=(11.5)*FS, weight="bold", color=NAVY)

out = sys.argv[1] if len(sys.argv) > 1 else "fig06_architecture.png"
fig.savefig(out, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.08)
print("wrote", out)
