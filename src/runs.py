"""
Run history: every finished run is saved as runs/<id>/results.json + report.html.

build_report.py --archive runs   saves a run
serve.py                         lists runs at /runs and serves one at /runs/<id>/
"""
import csv
import io
import json
import os
import pathlib
import re
import shutil
import time

# ids are timestamps; the strict pattern also blocks paths like ../ from the browser
RUN_ID = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}$")


def new_id(t=None):
    return time.strftime("%Y-%m-%d_%H%M%S", time.localtime(t))


def archive(root, results, report, t=None):
    """Copy one run's results.json and report.html into root/<id>/ and return that folder.
    Linked assets/ are inlined into the archived copy so saved runs stay self-contained snapshots."""
    d = pathlib.Path(root) / new_id(t)
    d.mkdir(parents=True)  # fails loudly if two runs share the same second
    shutil.copy2(results, d / "results.json")
    report = pathlib.Path(report)
    if (report.parent / "assets").is_dir():
        import inline
        (d / "report.html").write_text(inline.inline_assets(report.read_text(encoding="utf-8"), report.parent),
                                       encoding="utf-8")
    else:
        shutil.copy2(report, d / "report.html")
    return d


def list_runs(root):
    """Newest first: [{id, meta, metrics, importance}] for every saved run."""
    root = pathlib.Path(root)
    if not root.is_dir():
        return []
    out = []
    for d in sorted(root.iterdir(), reverse=True):
        f = d / "results.json"
        if not (RUN_ID.match(d.name) and f.is_file()):
            continue
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"Skipped run {d.name}: {e}")
            continue
        note = d / "note.txt"
        out.append({"id": d.name, "meta": r.get("meta", {}), "metrics": r.get("metrics", []),
                    "importance": r.get("importance", []),
                    "note": note.read_text(encoding="utf-8") if note.is_file() else ""})
    return out


# run history export: one row per saved run (GET /runs.csv); keys come from results.json "meta"
EXPORT_META = [("created", "created"), ("trees", "trees"), ("regions", "blocks"), ("folds", "folds"),
               ("region_layouts", "repeats"), ("threshold_ugL", "threshold"), ("places", "rows"),
               ("unsafe_share", "positive_rate"), ("n_clues", "n_features"),
               ("roc_auc_regions_mean", "spatial_auc"), ("roc_auc_regions_spread", "spatial_auc_sd"),
               ("best_f1", "best_f1"), ("best_f1_cutoff", "best_f1_cutoff"), ("f1_fair_cutoff", "f1_honest"),
               ("brier_calibrated", "brier_cal")]


def _cell(v):
    """Text that Excel would run as a formula gets a leading apostrophe (CSV injection guard)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def _num(v):
    return round(v, 4) if isinstance(v, float) else v


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def table(listed):
    """(header, rows) of list_runs() output, for the CSV and PDF exports: id, note, settings and headline
    scores, then each metric for both tests (random rows / unseen regions) and each clue's importance,
    in first-seen order."""
    mets, feats = [], []
    for r in listed:
        mets += [m[0] for m in r.get("metrics", []) if m[0] not in mets]
        feats += [f[0] for f in r.get("importance", []) if f[0] not in feats]
    head = (["run_id", "note"] + [k for k, _ in EXPORT_META] + ["clues"]
            + [f"{_slug(m)}_{t}" for m in mets for t in ("random_rows", "regions")]
            + [f"importance_{f}" for f in feats])
    rows = []
    for r in listed:
        m = r.get("meta", {}) or {}
        mt = {x[0]: x for x in r.get("metrics", [])}
        im = {x[0]: x[1] for x in r.get("importance", [])}
        rows.append([r["id"], r.get("note", "")] + [_num(m.get(k)) for _, k in EXPORT_META]
                    + [" ".join(m.get("features", []) or [])]
                    + [mt[n][i] if n in mt and len(mt[n]) > i else None for n in mets for i in (1, 2)]
                    + [im.get(f) for f in feats])
    return head, rows


def to_csv(listed):
    """CSV text of table(), with the formula guard on every text cell."""
    head, rows = table(listed)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    w.writerows([_cell(v) for v in r] for r in rows)
    return buf.getvalue()


NOTE_MAX = 300


def set_note(root, rid, note):
    """Save a short note with a run (runs/<id>/note.txt). An empty note clears it."""
    if not isinstance(note, str):
        raise ValueError("note must be text")
    note = note.strip()
    if len(note) > NOTE_MAX:
        raise ValueError(f"note is longer than {NOTE_MAX} characters")
    if not run_page(root, rid):  # also the path guard: only real run ids
        raise ValueError("no such run")
    (pathlib.Path(root) / rid / "note.txt").write_text(note, encoding="utf-8")


def run_page(root, rid):
    """Path to a saved run's report.html, or None for an unknown or malformed id."""
    if not RUN_ID.match(rid or ""):
        return None
    p = pathlib.Path(root) / rid / "report.html"
    return p if p.is_file() else None


def staged(name):
    """Name a run writes first, e.g. results.json -> results.new.json (keeps any folder: outputs/...)."""
    p = pathlib.Path(name)
    return str(p.with_name(p.stem + ".new" + p.suffix))


def promote(folder, names):
    """Swap every staged file into place, or none: a failed run must not leave old and new files mixed."""
    folder = pathlib.Path(folder)
    missing = [staged(n) for n in names if not (folder / staged(n)).is_file()]
    if missing:
        raise FileNotFoundError(f"run output missing: {missing}")
    for n in names:
        os.replace(folder / staged(n), folder / n)


def seed(root, results, report):
    """On first start, save the existing results as the first history entry, dated from the file."""
    results, report = pathlib.Path(results), pathlib.Path(report)
    if list_runs(root) or not (results.is_file() and report.is_file()):
        return None
    return archive(root, results, report, results.stat().st_mtime)
