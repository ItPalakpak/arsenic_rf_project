"""What-if prediction tests:  python -m unittest discover tests"""
import os
import pathlib
import sys
import tempfile
import time
import unittest

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import predict  # noqa: E402
import well_risk_rf  # noqa: E402

FEATS = ["ph", "rain"]


def tiny_model(flip=False):
    """High pH means unsafe (or the reverse with flip), so the score direction is easy to check."""
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"ph": rng.uniform(5, 9, 400), "rain": rng.uniform(0, 3000, 400)})
    y = ((X.ph > 7) ^ flip).astype(int)
    return {"model": RandomForestClassifier(n_estimators=10, random_state=0).fit(X, y), "features": FEATS}


class CleanTest(unittest.TestCase):
    def test_returns_values_in_feature_order(self):
        self.assertEqual(predict.clean({"rain": 10, "ph": 6.5}, FEATS), [6.5, 10.0])

    def test_rejects_missing_extra_and_bad_values(self):
        for bad in [{"ph": 6}, {"ph": 6, "rain": 1, "x": 2}, {"ph": "6", "rain": 1},
                    {"ph": float("nan"), "rain": 1}, {"ph": float("inf"), "rain": 1},
                    {"ph": True, "rain": 1}, {"ph": None, "rain": 1}, [6, 1], "ph=6"]:
            with self.assertRaises(ValueError, msg=repr(bad)):
                predict.clean(bad, FEATS)


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / "model.joblib"

    def tearDown(self):
        self.tmp.cleanup()

    def test_score_follows_the_model(self):
        joblib.dump(tiny_model(), self.path)
        m = predict.Model(self.path)
        self.assertEqual(m.features(), FEATS)
        self.assertGreater(m.score({"ph": 8.5, "rain": 1000}), .8)
        self.assertLess(m.score({"ph": 5.5, "rain": 1000}), .2)

    def test_reloads_after_a_new_run(self):
        joblib.dump(tiny_model(), self.path)
        m = predict.Model(self.path)
        high = m.score({"ph": 8.5, "rain": 1000})
        joblib.dump(tiny_model(flip=True), self.path)
        t = time.time() + 5
        os.utime(self.path, (t, t))  # make sure the timestamp changes even on coarse clocks
        self.assertLess(m.score({"ph": 8.5, "rain": 1000}), .2)
        self.assertGreater(high, .8)

    def test_missing_model_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            predict.Model(self.path).score({"ph": 7, "rain": 1})


class HistogramTest(unittest.TestCase):
    def test_edges_increase_for_any_threshold(self):
        v = np.array([0.5, 1.5, 3.0, 4.0, 7.0, 30.0, 200.0])
        for thr in (1, 2.5, 3, 5, 10, 50, 100):
            bins = well_risk_rf.hist_bins(v, thr)
            self.assertEqual(sum(c for _, c in bins), len(v), thr)
        self.assertEqual([l for l, _ in well_risk_rf.hist_bins(v, 10)],
                         ["0-1", "1-2", "2-5", "5-10", "10-50", "50-100", "100+"])


class TargetSummaryTest(unittest.TestCase):
    def test_median_and_max_ignore_negative_sentinels(self):
        s = well_risk_rf.target_summary(np.array([-1.0, 1.0, 2.0, 3.0, 14969.4]))
        self.assertEqual(s, {"target_median": 2.0, "target_max": 14969.4})


class WhatifPayloadTest(unittest.TestCase):
    def test_cell_values_line_up_with_map_cells(self):
        # three map squares (2-degree grid), each with its own pH so a mix-up would show
        df = pd.DataFrame({"lat": [1.0, 1.5, 11.0, 21.0], "lon": [1.0, 1.2, 11.0, -21.0],
                           "ph": [6.0, 6.2, 7.0, 8.0], "rain": [100.0, 300.0, 500.0, 900.0],
                           "as": [1.0, 2.0, 20.0, 50.0]})
        w = well_risk_rf.whatif_payload(df, "lat", "lon", FEATS, 2.0)
        grid = well_risk_rf._grid(df, "lat", "lon", 2.0).assign(ph=df.ph, rain=df.rain)
        expected = [[g.ph.median(), g.rain.median()] for _, g in grid.groupby(["gx", "gy"])]
        self.assertEqual(w["cells"], expected)
        self.assertEqual(w["ranges"]["ph"][0], 6.0)
        self.assertEqual(w["ranges"]["ph"][4], 8.0)
        self.assertEqual(w["features"], FEATS)


if __name__ == "__main__":
    unittest.main()
