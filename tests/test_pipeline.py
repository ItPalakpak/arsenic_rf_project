"""Pipeline tests (metrics, regions, studies, demo run):  python -m unittest discover tests"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(HERE))
import well_risk_rf  # noqa: E402


class TriageMetricsTest(unittest.TestCase):
    def test_perfect_ranking(self):
        y = np.array([0] * 8 + [1] * 2)
        p = np.linspace(0, 1, 10)
        m = well_risk_rf.triage_metrics(y, p)
        self.assertEqual(m["ROC-AUC"], 1.0)
        self.assertEqual(m["precision@top10%"], 1.0)  # the top 1 of 10 is unsafe
        self.assertEqual(m["recall@top20%"], 1.0)     # the top 2 of 10 hold both unsafe places
        self.assertAlmostEqual(m["base rate"], .2)
        self.assertEqual(m["best F1"], 1.0)

    def test_reversed_ranking(self):
        y = np.array([1] * 2 + [0] * 8)
        m = well_risk_rf.triage_metrics(y, np.linspace(0, 1, 10))
        self.assertEqual(m["ROC-AUC"], 0.0)
        self.assertEqual(m["precision@top10%"], 0.0)

    def test_tiny_data_still_takes_one_place(self):
        m = well_risk_rf.triage_metrics(np.array([1, 0, 0]), np.array([.9, .2, .1]))
        self.assertEqual(m["precision@top10%"], 1.0)


class SpatialBlocksTest(unittest.TestCase):
    def test_neighbours_share_a_region_and_far_groups_do_not(self):
        rng = np.random.default_rng(0)
        centers = [(10, 10), (-30, 100), (50, -100)]
        df = pd.DataFrame([(la + rng.normal(0, .2), lo + rng.normal(0, .2)) for la, lo in centers for _ in range(30)],
                          columns=["lat", "lon"])
        g = well_risk_rf.spatial_blocks(df, "lat", "lon", 3)
        for k in range(3):
            self.assertEqual(len(set(g[k * 30:(k + 1) * 30])), 1, k)
        self.assertEqual(len(set(g)), 3)

    def test_points_across_the_date_line_are_neighbours(self):
        # 179.9 E and 179.9 W are 22 km apart; flat lon/lat maths puts them 360 degrees apart
        df = pd.DataFrame({"lat": [0, 0, 0, 0, 40, 40, 40, 40],
                           "lon": [179.9, 179.8, -179.9, -179.8, 0, .1, .2, .3]})
        g = well_risk_rf.spatial_blocks(df, "lat", "lon", 2)
        self.assertEqual(len(set(g[:4])), 1)
        self.assertNotEqual(g[0], g[4])

    def test_polar_points_are_not_stretched(self):
        # at 70 N one degree of longitude is about 38 km, one degree of latitude about 111 km
        df = pd.DataFrame({"lat": [70, 70, 70, 71.5, 71.5, 71.5], "lon": [0, 1, 2, 0, 1, 2]})
        g = well_risk_rf.spatial_blocks(df, "lat", "lon", 2)
        self.assertEqual(g[0], g[1]); self.assertEqual(g[1], g[2])
        self.assertEqual(g[3], g[4]); self.assertNotEqual(g[0], g[3])


class LoadStudiesTest(unittest.TestCase):
    def test_reads_non_english_names(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "s.json"
            f.write_bytes(json.dumps([{"label": "Parañaque"}], ensure_ascii=False).encode("utf-8"))
            self.assertEqual(well_risk_rf.load_studies(f)[0]["label"], "Parañaque")

    def test_missing_file_gives_no_studies(self):
        self.assertEqual(well_risk_rf.load_studies(None), [])
        self.assertEqual(well_risk_rf.load_studies("nope.json"), [])


class ErrorsPayloadTest(unittest.TestCase):
    def test_counts_line_up_with_map_cells(self):
        # square A: one unsafe caught, one unsafe missed; square B: one false alarm, one safe skipped
        df = pd.DataFrame({"lat": [1.0, 1.5, 21.0, 21.5], "lon": [1.0, 1.2, -21.0, -21.2]})
        y = np.array([1, 1, 0, 0])
        p = np.array([.9, .1, .8, .1])
        e = well_risk_rf.errors_payload(df, "lat", "lon", y, p, .5, 2.0)
        keys = well_risk_rf._grid(df, "lat", "lon", 2.0).drop_duplicates().sort_values(["gx", "gy"])
        self.assertEqual(len(e), len(keys))
        by_square = dict(zip(map(tuple, keys.values), e))
        a = tuple(well_risk_rf._grid(df.iloc[[0]], "lat", "lon", 2.0).values[0])
        b = tuple(well_risk_rf._grid(df.iloc[[2]], "lat", "lon", 2.0).values[0])
        self.assertEqual(by_square[a], [2, 1, 0])  # [unsafe, unsafe missed, safe flagged]
        self.assertEqual(by_square[b], [0, 0, 1])


class CalibrationTest(unittest.TestCase):
    def setUp(self):
        # scores that run too high: the true chance is score squared
        rng = np.random.default_rng(0)
        self.p = rng.uniform(0, 1, 6000)
        self.y = (rng.uniform(0, 1, 6000) < self.p ** 2).astype(int)
        self.tests = np.array_split(rng.permutation(6000), 5)

    def test_calibrated_chances_match_what_happened(self):
        c = well_risk_rf.calibrate(self.y, self.p, self.tests)
        self.assertLess(c["brier_cal"], c["brier_raw"])
        for _, chance, actual, n in c["table"]:
            self.assertAlmostEqual(chance, actual, delta=.08)
            self.assertGreater(n, 0)

    def test_mapping_is_monotone_and_bounded(self):
        iso = well_risk_rf.calibrate(self.y, self.p, self.tests)["model"]
        out = iso.predict(np.linspace(-1, 2, 50))
        self.assertTrue(np.all(np.diff(out) >= 0))
        self.assertTrue(np.all((out >= 0) & (out <= 1)))


class PublishedMapTest(unittest.TestCase):
    def test_reads_values_at_points_and_marks_gaps(self):
        try:
            import rasterio
            from rasterio.transform import from_origin
        except ImportError:
            self.skipTest("rasterio not installed")
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "p.tif"
            grid = np.array([[.1, .2], [.3, -1]], dtype="float32")  # -1 = no data
            with rasterio.open(f, "w", driver="GTiff", width=2, height=2, count=1, dtype="float32",
                               crs="EPSG:4326", transform=from_origin(0, 2, 1, 1), nodata=-1) as dst:
                dst.write(grid, 1)
            v = well_risk_rf.sample_published(f, np.array([1.5, 1.5, .5, .5, 50]), np.array([.5, 1.5, .5, 1.5, 50]))
        np.testing.assert_allclose(v[:3], [.1, .2, .3], rtol=1e-6)
        self.assertTrue(np.isnan(v[3]))  # no-data pixel
        self.assertTrue(np.isnan(v[4]))  # outside the map

    def test_missing_file_gives_none(self):
        self.assertIsNone(well_risk_rf.sample_published("nope.tif", np.array([0.0]), np.array([0.0])))

    def test_agreement_summary(self):
        rng = np.random.default_rng(0)
        ours = rng.uniform(0, 1, 1000)
        theirs = np.clip(ours + rng.normal(0, .05, 1000), 0, 1)
        theirs[:10] = np.nan
        y = (rng.uniform(0, 1, 1000) < ours).astype(int)
        c = well_risk_rf.published_comparison(y, ours, ours, theirs)
        self.assertEqual(c["n"], 990)
        self.assertGreater(c["spearman"], .9)
        self.assertGreater(c["top10_overlap"], .7)
        self.assertLess(c["mean_abs_diff"], .1)
        self.assertGreater(c["auc_published"], .6)


class DemoRunTest(unittest.TestCase):
    def test_demo_run_end_to_end(self):
        # runs in a temp folder so the real outputs (png, csv, json) are never touched
        with tempfile.TemporaryDirectory() as d:
            out = subprocess.run([sys.executable, str(HERE / "well_risk_rf.py"), "--demo", "--trees", "10",
                                  "--blocks", "10", "--repeats", "2", "--out", "ranked.csv",
                                  "--export-json", "results.json", "--model", "model.joblib"],
                                 cwd=d, capture_output=True, text=True, timeout=300)
            self.assertEqual(out.returncode, 0, out.stdout[-2000:] + out.stderr[-2000:])
            r = json.loads((pathlib.Path(d) / "results.json").read_text())
            names = [row[0] for row in r["metrics"]]
            self.assertIn("ROC-AUC", names)
            self.assertLess(r["meta"]["spatial_auc"], r["metrics"][0][1])  # region test is harder than random rows
            self.assertEqual(len(r["meta"]["spatial_auc_runs"]), 2)
            self.assertLessEqual({"Random picking", "Logistic regression", "Random forest"}, {b[0] for b in r["baselines"]})
            self.assertEqual(len(r["budget"]), 21)  # 0%, 5%, ..., 100% of places tested
            self.assertEqual(r["budget"][-1][2], round(r["meta"]["positive_rate"] * r["meta"]["rows"]))  # test all: find all
            self.assertEqual(len(r["perm_importance"]), r["meta"]["n_features"])
            self.assertIn("f1_honest", r["meta"])
            self.assertEqual(len(r["errors"]), len(r["cells"]))
            self.assertEqual(len(r["whatif"]["oof_chance"]), len(r["cells"]))
            self.assertIn("brier_cal", r["meta"])
            self.assertTrue(r["calibration"])
            self.assertTrue((pathlib.Path(d) / "model.joblib").is_file())
            self.assertEqual(len(pd.read_csv(pathlib.Path(d) / "ranked.csv")), r["meta"]["rows"])



class ClassBalanceAndTreeTest(unittest.TestCase):
    def test_class_balance_counts_and_round_shares(self):
        y = np.array([1, 0, 0, 0, 1, 1, 0, 0])
        cb = well_risk_rf.class_balance(y, [np.array([0, 1, 2, 3]), np.array([4, 5, 6, 7])])
        self.assertEqual((cb["unsafe"], cb["safe"]), (3, 5))
        self.assertEqual(cb["rounds"], [[4, 1, 0.25], [4, 2, 0.5]])

    def test_example_tree_counts_add_up(self):
        rng = np.random.default_rng(0)
        X = pd.DataFrame({"a": rng.normal(size=2000), "b": rng.normal(size=2000)})
        y = ((X["a"] + rng.normal(scale=.5, size=2000)) > 1).astype(int).values
        nodes = well_risk_rf.example_tree(X, y, depth=2, leaf=50)
        self.assertEqual(nodes[0]["n"], 2000)
        self.assertAlmostEqual(nodes[0]["unsafe"], round(y.mean(), 3))
        for nd in nodes:
            if nd["l"] >= 0:  # children split the parent's places exactly
                self.assertEqual(nodes[nd["l"]]["n"] + nodes[nd["r"]]["n"], nd["n"])
                self.assertIn(nd["f"], ("a", "b"))

if __name__ == "__main__":
    unittest.main()
