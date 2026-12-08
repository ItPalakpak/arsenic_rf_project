"""
Run history: every finished run is saved as runs/<id>/results.json + report.html.

build_report.py --archive runs   saves a run
serve.py                         lists runs at /runs and serves one at /runs/<id>/
"""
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
