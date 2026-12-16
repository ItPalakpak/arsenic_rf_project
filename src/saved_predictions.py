"""
Saved what-if predictions: one JSON object per line in predictions.jsonl (append only).

serve.py saves at POST /predictions, lists at GET /predictions, exports GET /predictions.csv and .pdf, and
hides one at POST /predictions/hide. Hiding appends {"hide": line}: the saved line itself stays.
"""
import csv
import io
import json
import pathlib
import threading
import time

NOTE_MAX = 300
SOURCE_MAX = 120
_LOCK = threading.Lock()  # two saves at once must not interleave their lines
FIXED = ["saved_at", "note", "source", "run_id", "score", "cutoff", "above_cutoff", "chance"]


def text(value, name, limit):
    """Optional short text from the browser: a string (or missing) of at most `limit` characters."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{name} is longer than {limit} characters")
    return value


def add(path, values, score, cutoff, run_id, note="", source="", chance=None):
    """Append one saved prediction and return it. `chance` is the calibrated chance, if the model has one."""
    rec = {"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note, "source": source,
           "run_id": run_id, "score": round(float(score), 4), "cutoff": cutoff,
           "above_cutoff": None if cutoff is None else bool(score >= cutoff),
           "chance": None if chance is None else round(float(chance), 4), "values": values}
    with _LOCK, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def _read(path):
    """(saved predictions as {line: record}, hidden line numbers). Broken lines are skipped with a message."""
    path = pathlib.Path(path)
    recs, hidden = {}, set()
    if not path.is_file():
        return recs, hidden
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if isinstance(rec, dict) and isinstance(rec.get("hide"), int):
                hidden.add(rec["hide"])
                continue
            if not isinstance(rec, dict) or not isinstance(rec.get("values"), dict):
                raise ValueError("not a saved prediction")
        except ValueError as e:
            print(f"Skipped line {n} of {path.name}: {e}")
            continue
        rec.setdefault("chance", None)
        recs[n] = dict(rec, line=n)
    return recs, hidden


def load(path):
    """Saved predictions that are not hidden, newest first. Each has its file line number as "line"."""
    recs, hidden = _read(path)
    return [r for n, r in sorted(recs.items(), reverse=True) if n not in hidden]


def hide(path, line):
    """Hide the saved prediction on `line` from the page and the CSV. Nothing is deleted:
    a marker is appended, so removing that marker line brings the prediction back."""
    recs, hidden = _read(path)
    if isinstance(line, bool) or not isinstance(line, int) or line not in recs or line in hidden:
        raise ValueError("no such saved prediction")
    with _LOCK, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"hide": line, "hidden_at": time.strftime("%Y-%m-%d %H:%M:%S")}) + "\n")


def _cell(v):
    # Excel runs text that starts with these as a formula; a leading ' keeps it plain text
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def table(records):
    """(header, rows) for the CSV and PDF exports: the fixed columns, then one column per feature
    (in first-seen order)."""
    feats = []
    for r in records:
        feats += [f for f in r["values"] if f not in feats]
    return FIXED + feats, [[r.get(k) for k in FIXED] + [r["values"].get(f) for f in feats] for r in records]


def to_csv(records):
    """CSV text of table(), with the formula guard on every text cell."""
    head, rows = table(records)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    w.writerows([_cell(v) for v in r] for r in rows)
    return buf.getvalue()
