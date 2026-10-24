"""
Run settings sent by the page's "Run experiment" button, checked before serve.py starts a run.

Only checked values ever reach the command line, and the command is a list (no shell),
so nothing typed in the page can become part of a command.
"""
import csv
import math

LIMITS = {"trees": (10, 300), "blocks": (10, 300), "threshold": (1.0, 100.0)}
NOT_FEATURES = ("Latitude", "Longitude", "As_ppb")
LABELS = {"blocks": "regions"}  # the page's word for spatial blocks


def allowed_features(csv_path):
    """Predictor columns of the data file (its header row minus coordinates and target)."""
    with open(csv_path, newline="", encoding="latin-1") as f:
        header = next(csv.reader(f))
    return [c for c in header if c not in NOT_FEATURES]


def _number(body, key, default, whole):
    v, name = body.get(key, default), LABELS.get(key, key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a number")
    if whole:
        if v != int(v):
            raise ValueError(f"{name} must be a whole number")
        v = int(v)
    lo, hi = LIMITS[key]
    if not lo <= v <= hi:
        raise ValueError(f"{name} must be between {lo:g} and {hi:g}")
    return v


def check(body, allowed, defaults):
    """Clean {trees, blocks, threshold, features} from the browser. Missing keys use `defaults`."""
    body = {} if body is None else body
    if not isinstance(body, dict):
        raise ValueError("settings must be a JSON object")
    extra = sorted(set(body) - set(defaults))
    if extra:
        raise ValueError(f"unknown settings: {extra}")
    feats = body.get("features", defaults["features"])
    if not isinstance(feats, list) or not feats or not all(isinstance(f, str) for f in feats):
        raise ValueError("features must be a list with at least one clue")
    if len(set(feats)) != len(feats):
        raise ValueError("features has duplicates")
    unknown = [f for f in feats if f not in allowed]
    if unknown:
        raise ValueError(f"unknown features: {unknown}")
    return {"trees": _number(body, "trees", defaults["trees"], True),
            "blocks": _number(body, "blocks", defaults["blocks"], True),
            "threshold": float(_number(body, "threshold", defaults["threshold"], False)),
            "features": list(feats)}
