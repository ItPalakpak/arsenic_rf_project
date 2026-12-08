"""Run settings tests:  python -m unittest discover tests"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import run_settings as rs  # noqa: E402

ALLOWED = ["pet", "precip", "temp", "twi"]
DEFAULTS = {"trees": 100, "blocks": 100, "threshold": 10.0, "features": ["pet", "precip"]}


class CheckTest(unittest.TestCase):
    def test_empty_body_uses_defaults(self):
        for body in (None, {}):
            self.assertEqual(rs.check(body, ALLOWED, DEFAULTS), DEFAULTS)

    def test_valid_settings_are_cleaned(self):
        got = rs.check({"trees": 20.0, "blocks": 30, "threshold": 50, "features": ["twi", "temp"]},
                       ALLOWED, DEFAULTS)
        self.assertEqual(got, {"trees": 20, "blocks": 30, "threshold": 50.0, "features": ["twi", "temp"]})
        self.assertIsInstance(got["trees"], int)

    def test_limits_are_inclusive(self):
        self.assertEqual(rs.check({"trees": 10, "blocks": 300, "threshold": 1}, ALLOWED, DEFAULTS)["trees"], 10)
        self.assertEqual(rs.check({"threshold": 100}, ALLOWED, DEFAULTS)["threshold"], 100.0)

    def test_bad_values_are_rejected(self):
        bad = [{"trees": 9}, {"trees": 301}, {"trees": 20.5}, {"trees": "100"}, {"trees": True},
               {"blocks": 5}, {"threshold": 0.5}, {"threshold": 101}, {"threshold": float("nan")},
               {"features": []}, {"features": "pet"}, {"features": ["pet", "pet"]},
               {"features": ["pet", "As_ppb"]}, {"features": ["pet; rm -rf /"]}, {"features": [1]},
               {"cell_deg": 1}, [1, 2], "trees=100"]
        for body in bad:
            with self.assertRaises(ValueError, msg=repr(body)):
                rs.check(body, ALLOWED, DEFAULTS)


class AllowedFeaturesTest(unittest.TestCase):
    def test_header_minus_coordinates_and_target(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "data.csv"
            p.write_text("Latitude,Longitude,As_ppb,pet,twi\n1,2,3,4,5\n", encoding="utf-8")
            self.assertEqual(rs.allowed_features(p), ["pet", "twi"])


if __name__ == "__main__":
    unittest.main()
