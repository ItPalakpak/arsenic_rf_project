"""
What-if predictions from the model that well_risk_rf.py --model saves.

serve.py calls Model.score() for POST /predict. Only ever load a model file this
project wrote: joblib files are pickles and can run code when loaded.
"""
import math
import pathlib


class Model:
    """Loads model.joblib on first use and again whenever the file changes (after each run)."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        self._mtime = None
        self._bundle = None

    def _load(self):
        mtime = self.path.stat().st_mtime  # FileNotFoundError until the first run with --model
        if mtime != self._mtime:
            import joblib  # lazy: serve.py itself needs only the standard library
            self._bundle = joblib.load(self.path)
            self._mtime = mtime
        return self._bundle

    def features(self):
        return list(self._load()["features"])

    def score(self, values):
        """Risk score (0-1) for one location given as {feature: number}."""
        b = self._load()
        row = clean(values, b["features"])
        import pandas as pd
        return float(b["model"].predict_proba(pd.DataFrame([row], columns=b["features"]))[0, 1])

    def chance(self, score):
        """Calibrated chance (0-1) for a risk score, or None for models saved before calibration."""
        cal = self._load().get("calibrator")
        return None if cal is None else float(cal.predict([score])[0])


def clean(values, features):
    """Check the browser's input: exactly these features, each a finite number. Returns them in order."""
    if not isinstance(values, dict):
        raise ValueError("expected a JSON object of feature values")
    missing = [f for f in features if f not in values]
    extra = [k for k in values if k not in features]
    if missing or extra:
        raise ValueError(f"missing {missing}, unexpected {extra}")
    row = []
    for f in features:
        v = values[f]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{f} must be a finite number")
        row.append(float(v))
    return row
