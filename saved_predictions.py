"""
Saved what-if predictions: one JSON object per line in predictions.jsonl (append only).

serve.py saves at POST /predictions, lists at GET /predictions and exports GET /predictions.csv.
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
_FIXED = ["saved_at", "note", "source", "run_id", "score", "cutoff", "above_cutoff"]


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


def add(path, values, score, cutoff, run_id, note="", source=""):
    """Append one saved prediction and return it."""
    rec = {"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note, "source": source,
           "run_id": run_id, "score": round(float(score), 4), "cutoff": cutoff,
           "above_cutoff": None if cutoff is None else bool(score >= cutoff), "values": values}
    with _LOCK, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def load(path):
    """All saved predictions, newest first. Broken lines are skipped with a message."""
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if not isinstance(rec, dict) or not isinstance(rec.get("values"), dict):
                raise ValueError("not a saved prediction")
        except ValueError as e:
            print(f"Skipped line {n} of {path.name}: {e}")
            continue
        out.append(rec)
    return out[::-1]


def _cell(v):
    # Excel runs text that starts with these as a formula; a leading ' keeps it plain text
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def to_csv(records):
    """CSV text: the fixed columns, then one column per feature (in first-seen order)."""
    feats = []
    for r in records:
        feats += [f for f in r["values"] if f not in feats]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(_FIXED + feats)
    for r in records:
        w.writerow([_cell(r.get(k)) for k in _FIXED] + [r["values"].get(f) for f in feats])
    return buf.getvalue()
