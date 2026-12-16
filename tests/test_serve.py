"""Server host-guard and cloud/tunnel configuration tests:  python -m unittest discover tests"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import serve  # noqa: E402


class HostOkTest(unittest.TestCase):
    def test_local_hosts_allowed_by_default(self):
        for h in ("localhost", "localhost:8000", "127.0.0.1", "127.0.0.1:8010", "LOCALHOST:8000"):
            self.assertTrue(serve.host_ok(h), h)
        for bad in ("", "evil.com", "arsenic-rf-report.onrender.com", "demo.trycloudflare.com"):
            self.assertFalse(serve.host_ok(bad), bad)

    def test_render_hostname_allowed_only_when_configured(self):
        rh = "arsenic-rf-report.onrender.com"
        self.assertTrue(serve.host_ok(rh, render_host=rh))
        self.assertTrue(serve.host_ok(rh + ":10000", render_host=rh))
        self.assertFalse(serve.host_ok("other-app.onrender.com", render_host=rh))
        self.assertFalse(serve.host_ok("demo.trycloudflare.com", render_host=rh))

    def test_tunnel_allows_single_subdomain_trycloudflare_only(self):
        self.assertTrue(serve.host_ok("bright-river-42.trycloudflare.com", allow_tunnel=True))
        self.assertTrue(serve.host_ok("bright-river-42.trycloudflare.com:443", allow_tunnel=True))
        for bad in ("trycloudflare.com", ".trycloudflare.com", "evil-trycloudflare.com",
                    "a.b.trycloudflare.com", "bad_char.trycloudflare.com"):
            self.assertFalse(serve.host_ok(bad, allow_tunnel=True), bad)


class FindCsvTest(unittest.TestCase):
    def test_bare_name_falls_back_to_data_folder(self):
        # the pre-2026-12-08 command passed the bare file name; the file now lives in data/
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "data").mkdir()
            f = pathlib.Path(d) / "data" / "x.csv"
            f.write_text("a\n1\n", encoding="utf-8")
            self.assertEqual(serve.find_csv(d, "x.csv"), f)
            self.assertEqual(serve.find_csv(d, "data/x.csv"), f)
            self.assertIsNone(serve.find_csv(d, "y.csv"))


class ConfigureModeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        (self.dir / "wells.csv").write_text("Latitude,Longitude,As_ppb,pet,twi\n1,2,3,4,5\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_local_with_csv_enables_run(self):
        args = serve.configure(["--csv", "wells.csv", "--no-browser"], env={}, here=self.dir)
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8000)
        self.assertTrue(serve.CAN_RUN)
        self.assertEqual(serve.ALLOWED, ["pet", "twi"])

    def test_missing_csv_starts_in_read_only_mode(self):
        serve.configure(["--csv", "missing.csv", "--no-browser"], env={}, here=self.dir)
        self.assertFalse(serve.CAN_RUN)
        self.assertIn("CSV not found", serve.RUN_REASON)
        self.assertEqual(serve.ALLOWED, list(serve.FEATURES))

    def test_render_env_binds_all_interfaces_and_disables_run(self):
        env = {"RENDER_EXTERNAL_HOSTNAME": "arsenic-rf-report.onrender.com", "PORT": "10000"}
        args = serve.configure(["--csv", "wells.csv", "--no-browser"], env=env, here=self.dir)
        self.assertEqual(args.host, "0.0.0.0")
        self.assertEqual(args.port, 10000)
        self.assertFalse(serve.CAN_RUN)
        self.assertEqual(serve.RENDER_HOST, "arsenic-rf-report.onrender.com")


class ShownRunTest(unittest.TestCase):
    def test_status_names_the_run_on_show_and_follows_the_file(self):
        old = serve.OUT
        with tempfile.TemporaryDirectory() as d:
            serve.OUT = pathlib.Path(d)
            try:
                self.assertIsNone(serve.snapshot()["shown"])  # no results yet
                f = serve.OUT / "results.json"
                f.write_text('{"meta": {"created": "2026-12-07 17:25:44"}}', encoding="utf-8")
                self.assertEqual(serve.snapshot()["shown"], "2026-12-07 17:25:44")
                f.write_text('{"meta": {"created": "2026-12-16 09:00:00"}}', encoding="utf-8")
                os.utime(f, (1, 1))  # a different time stamp even on a coarse clock
                self.assertEqual(serve.snapshot()["shown"], "2026-12-16 09:00:00")
            finally:
                serve.OUT = old


if __name__ == "__main__":
    unittest.main()
