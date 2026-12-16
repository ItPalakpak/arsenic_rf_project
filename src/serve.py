#!/usr/bin/env python3
"""
Local (and cloud-demo) server for the arsenic report. One click on "Run the model" in the page
runs well_risk_rf.py, then build_report.py, then reloads the page with new results.

  python src/serve.py --csv data/arsenic_concentrations_predictor_data.csv
  (opens http://localhost:8000)

Standard library only (PDF exports also need reportlab). Locally binds to 127.0.0.1, so it is reachable only from your
own computer (pass --allow-tunnel for a temporary *.trycloudflare.com defense link).
On Render (RENDER_EXTERNAL_HOSTNAME + PORT), binds 0.0.0.0:$PORT in read-only demo mode
(Report, Run history and What if? work live; live retraining is disabled).
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import inline
import pdf_export
import predict
import run_settings
import runs
import saved_predictions

HERE = pathlib.Path(__file__).resolve().parent   # src/
ROOT = HERE.parent                               # project folder; runs start here
OUT = ROOT / "outputs"                           # run outputs, saved runs, saved predictions
WEB = ROOT / "report"                            # page template, assets/, built report.html
RUNS = OUT / "runs"
MODEL = predict.Model(OUT / "model.joblib")
PREDS = OUT / "predictions.jsonl"
MODEL_LOCK = threading.Lock()  # one load at a time when several requests arrive together
MAX_BODY = 4096
MAX_TABLE = 100_000  # POST /compare.pdf sends the whole comparison table
FEATURES = ("pet precip aridity temp aet alpha_Priestley_Taylor twi "
            "clay_topsoil pH_subsoil sand_subsoil fluvisols").split()

CLOUD_NO_RUN = ("Live retraining is disabled on the free cloud demo (CPU/RAM limit). "
                "What if? and Run history work live; re-run locally or via start_tunnel.bat.")


def find_csv(here, csv_arg):
    """Path to the data CSV if present (next to `here` or as given), else None."""
    if not csv_arg:
        return None
    # also data/<name>: older commands pass the bare file name from before the data/ folder existed
    name = pathlib.Path(csv_arg).name
    for p in (pathlib.Path(here) / csv_arg, pathlib.Path(csv_arg), pathlib.Path(here) / "data" / name):
        if p.is_file():
            return p
    return None


def host_ok(host_header, render_host="", allow_tunnel=False, extra_hosts=()):
    """Allow localhost/127.0.0.1, Render's hostname when deployed, or *.trycloudflare.com in tunnel mode."""
    h = (host_header or "").split(":", 1)[0].strip().lower()
    if not h:
        return False
    allowed = {"localhost", "127.0.0.1"}
    if render_host:
        allowed.add(render_host.strip().lower())
    allowed.update(x.strip().lower() for x in extra_hosts if x and x.strip())
    if h in allowed:
        return True
    if allow_tunnel and h.endswith(".trycloudflare.com") and len(h) > len(".trycloudflare.com"):
        sub = h[:-len(".trycloudflare.com")]
        return "." not in sub and all(c.isalnum() or c == "-" for c in sub)
    return False


# Runtime configuration populated by configure() / main()
ARGS = None
CSV_PATH = None
RENDER_HOST = ""
EXTRA_HOSTS = ()
ALLOW_TUNNEL = False
CAN_RUN = False
RUN_REASON = ""
ALLOWED = list(FEATURES)
DEFAULTS = {"trees": 100, "blocks": 100, "threshold": 10.0, "features": FEATURES}

STATE = {"state": "idle", "log": [], "started": None, "step": ""}
LOCK = threading.Lock()


def log(line):
    with LOCK:
        STATE["log"] = (STATE["log"] + [line])[-200:]


OUTPUTS = ["outputs/results.json", "outputs/model.joblib", "outputs/ranked_wells.csv",
           "report/report.html"]  # relative to ROOT, swapped in together


def commands(s):
    """The two steps of a run; `s` is the output of run_settings.check(). Both write staged files
    (results.new.json, ...); pipeline() swaps them in only when both steps succeed."""
    py, st = sys.executable, runs.staged
    csv_arg = str(CSV_PATH) if CSV_PATH else ARGS.csv
    return [
        ("training", [py, "-u", "src/well_risk_rf.py", "--csv", csv_arg, "--lat", "Latitude",
                      "--lon", "Longitude", "--target", "As_ppb", "--missing", "-9999",
                      "--blocks", str(s["blocks"]), "--trees", str(s["trees"]), "--threshold", str(s["threshold"]),
                      "--repeats", str(ARGS.repeats), "--export-json", st("outputs/results.json"),
                      "--model", st("outputs/model.joblib"), "--out", st("outputs/ranked_wells.csv"), "--features", *s["features"]]),
        ("building report", [py, "-u", "src/build_report.py", "--results", st("outputs/results.json"),
                             "--template", "report/report_template.html", "--out", st("report/report.html")]),
    ]


def pipeline(s):
    log(f"settings: {s['trees']} trees, {s['blocks']} regions, threshold {s['threshold']:g} µg/L, "
        f"{len(s['features'])} clues")
    try:
        for name, cmd in commands(s):
            with LOCK:
                STATE["step"] = name
            log(f"--- {name} ---")
            p = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in p.stdout:
                log(line.rstrip())
            if p.wait() != 0:
                raise RuntimeError(f"{name} failed (exit code {p.returncode}); the last good results are kept")
        with MODEL_LOCK:  # no What if? load while the model file is swapped
            runs.promote(ROOT, OUTPUTS)
        log(f"Saved run to {runs.archive(RUNS, OUT / 'results.json', WEB / 'report.html')}")
        with LOCK:
            STATE["state"] = "done"
    except Exception as e:  # report to the page instead of dying silently
        log(f"ERROR: {e}")
        with LOCK:
            STATE["state"] = "error"


SHOWN = {}  # {"key": (file, modified time), "created": ...}: results.json is read again only when it changes


def shown_run():
    """When the run behind the latest page was made, so an open page can tell that it is out of date.
    Not the newest saved run: an earlier run may be the one on show."""
    f = OUT / "results.json"
    try:
        key = (str(f), f.stat().st_mtime_ns)
        if SHOWN.get("key") != key:
            created = json.loads(f.read_text(encoding="utf-8")).get("meta", {}).get("created")
            SHOWN.update(key=key, created=created)
    except (OSError, ValueError):
        return None
    return SHOWN["created"]


def snapshot():
    with LOCK:
        s = dict(STATE)
    s["shown"] = shown_run()
    s["elapsed"] = int(time.time() - s["started"]) if s["started"] and s["state"] == "running" else 0
    s.pop("started")
    return s


class H(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _head(self, code, ctype="application/json", length=0, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype if ctype == "application/pdf" else ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _send(self, code, body, ctype="application/json", extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self._head(code, ctype, len(data), extra)
        self.wfile.write(data)

    def _pdf(self, name, make):
        """Send the PDF that make() returns as a download."""
        try:
            data = make()
        except ValueError as e:
            return self._send(400, json.dumps({"error": str(e)}))
        except pdf_export.Missing as e:
            return self._send(503, json.dumps({"error": str(e)}))
        except Exception as e:  # report to the page instead of a dropped connection
            print(f"PDF export failed: {e!r}")
            return self._send(500, json.dumps({"error": "the PDF could not be made, see the server window"}))
        self._send(200, data, "application/pdf", {"Content-Disposition": f'attachment; filename="{name}"'})

    def _compare_pdf(self):
        """POST /compare.pdf: {a, b, rows} = two run ids and the comparison table as the page shows it."""
        body = self._body(MAX_TABLE)
        if not isinstance(body, dict):
            raise ValueError("expected a JSON object with a, b and rows")
        a, b = body.get("a"), body.get("b")
        if not all(isinstance(x, str) and runs.run_page(RUNS, x) for x in (a, b)):
            raise ValueError("no such run")
        return pdf_export.compare_pdf(a, b, body.get("rows"))

    def _host_ok(self):
        return host_ok(self.headers.get("Host", ""), RENDER_HOST, ALLOW_TUNNEL, EXTRA_HOSTS)

    def do_HEAD(self):
        if not self._host_ok():
            return self._head(403)
        if self.path in ("/", "/report.html"):
            return self._head(200, "text/html")
        if self.path == "/status":
            return self._head(200)
        self._head(404)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, '{"error":"bad host"}')
        if self.path in ("/", "/report.html"):
            page = WEB / "report.html"
            if not page.exists():
                page = WEB / "report_template.html"
            return self._send(200, page.read_bytes(), "text/html")
        if self.path == "/favicon.ico" and (WEB / "assets" / "favicon.svg").is_file():
            return self._send(200, (WEB / "assets" / "favicon.svg").read_bytes(), "image/svg+xml")
        asset = inline.asset_path(WEB, self.path)
        if asset:
            return self._send(200, asset[0].read_bytes(), asset[1])
        if self.path == "/status":
            return self._send(200, json.dumps(snapshot()))
        if self.path == "/settings":
            return self._send(200, json.dumps({"limits": run_settings.LIMITS, "allowed": ALLOWED,
                                               "defaults": DEFAULTS, "can_run": CAN_RUN, "reason": RUN_REASON}))
        if self.path == "/runs":
            return self._send(200, json.dumps(runs.list_runs(RUNS)))
        if self.path == "/runs.csv":  # run history export, one row per run (utf-8-sig so Excel shows µ)
            return self._send(200, runs.to_csv(runs.list_runs(RUNS)).encode("utf-8-sig"), "text/csv",
                              {"Content-Disposition": 'attachment; filename="run_history.csv"'})
        if self.path == "/runs.pdf":
            return self._pdf("run_history.pdf", lambda: pdf_export.runs_pdf(*runs.table(runs.list_runs(RUNS))))
        if self.path == "/runs.json":
            return self._send(200, json.dumps(runs.list_runs(RUNS), indent=1), "application/json",
                              {"Content-Disposition": 'attachment; filename="run_history.json"'})
        if self.path.startswith("/runs/"):
            page = runs.run_page(RUNS, self.path[len("/runs/"):].rstrip("/"))
            if page:
                return self._send(200, page.read_bytes(), "text/html")
        if self.path == "/predictions":
            return self._send(200, json.dumps(saved_predictions.load(PREDS)))
        if self.path == "/predictions.csv":
            # utf-8-sig adds the byte-order mark Excel needs to show accents and µ correctly
            body = saved_predictions.to_csv(saved_predictions.load(PREDS)).encode("utf-8-sig")
            return self._send(200, body, "text/csv",
                              {"Content-Disposition": 'attachment; filename="saved_predictions.csv"'})
        if self.path == "/predictions.pdf":
            return self._pdf("saved_predictions.pdf", lambda: pdf_export.predictions_pdf(
                *saved_predictions.table(saved_predictions.load(PREDS)), saved_predictions.FIXED))
        self._send(404, '{"error":"not found"}')

    def do_POST(self):
        # The custom header forces a CORS preflight for other websites, which we never allow.
        if not self._host_ok() or self.headers.get("X-Requested-With") != "report":
            return self._refuse(403, '{"error":"forbidden"}')
        if self.path in ("/predict", "/predictions"):
            return self._predict(save=self.path == "/predictions")
        if self.path == "/compare.pdf":
            return self._pdf("run_comparison.pdf", self._compare_pdf)
        if self.path == "/predictions/hide":
            return self._small_write(lambda b: saved_predictions.hide(PREDS, b.get("line")))
        if self.path.startswith("/runs/") and self.path.endswith("/note"):
            rid = self.path[len("/runs/"):-len("/note")]
            return self._small_write(lambda b: runs.set_note(RUNS, rid, b.get("note")))
        if self.path != "/run":
            return self._refuse(404, '{"error":"not found"}')
        if not CAN_RUN:
            return self._refuse(403, json.dumps({"error": RUN_REASON or CLOUD_NO_RUN}))
        try:
            settings = run_settings.check(self._body(), ALLOWED, DEFAULTS)
        except ValueError as e:  # nothing runs on bad settings
            return self._send(400, json.dumps({"error": str(e)}))
        with LOCK:
            busy = STATE["state"] == "running"
            if not busy:
                STATE.update(state="running", log=[], started=time.time(), step="")
        if not busy:
            threading.Thread(target=pipeline, args=(settings,), daemon=True).start()
        self._send(200, json.dumps(snapshot()))

    def _refuse(self, code, body):
        """Answer a POST that is not handled. Its body is read first: closing with unread data makes
        Windows abort the connection now and then, and the browser never sees the answer."""
        try:
            self.rfile.read(min(max(int(self.headers.get("Content-Length") or 0), 0), MAX_TABLE))
        except ValueError:
            pass
        self._send(code, body)

    def _body(self, limit=MAX_BODY):
        """Parsed JSON body, or None when there is none. Raises ValueError if too large or not JSON."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("bad Content-Length")
        if n <= 0:
            return None
        if n > limit:
            raise ValueError("body too large")
        return json.loads(self.rfile.read(n))

    def _small_write(self, action):
        """POST with a small JSON object body that `action(body)` checks and saves. 400 on bad input."""
        try:
            body = self._body()
            if not isinstance(body, dict):
                raise ValueError("expected a JSON object")
            action(body)
        except ValueError as e:
            return self._send(400, json.dumps({"error": str(e)}))
        self._send(200, '{"ok":true}')

    def _predict(self, save=False):
        """POST /predict: body = feature values. POST /predictions: body = {values, note, source}, saved."""
        try:
            body = self._body()
            if body is None:
                raise ValueError("body missing")
            values = body
            if save:
                if not isinstance(body, dict):
                    raise ValueError("expected a JSON object with values, note and source")
                values = body.get("values")
                note = saved_predictions.text(body.get("note"), "note", saved_predictions.NOTE_MAX)
                source = saved_predictions.text(body.get("source"), "source", saved_predictions.SOURCE_MAX)
                with LOCK:
                    busy = STATE["state"] == "running"
                if busy:  # the model is about to change, so the saved run id would be wrong
                    return self._send(409, '{"error":"a run is in progress; save again when it finishes"}')
            with MODEL_LOCK:
                score = MODEL.score(values)
                chance = MODEL.chance(score)
                feats = MODEL.features()
        except FileNotFoundError:
            return self._send(409, '{"error":"no model yet: run the model first"}')
        except ValueError as e:  # bad JSON or bad feature values
            return self._send(400, json.dumps({"error": str(e)}))
        except Exception as e:  # report to the page instead of a dropped connection
            print(f"predict failed: {e!r}")
            return self._send(500, json.dumps({"error": "prediction failed, see the server window"}))
        if not save:
            return self._send(200, json.dumps({"score": round(score, 4),
                                               "chance": None if chance is None else round(chance, 4)}))
        latest = runs.list_runs(RUNS)[:1]
        rec = saved_predictions.add(PREDS, dict(zip(feats, predict.clean(values, feats))), score,
                                    latest[0]["meta"].get("best_f1_cutoff") if latest else None,
                                    latest[0]["id"] if latest else None, note, source, chance=chance)
        self._send(200, json.dumps(rec))


def rebuild_if_stale():
    """After a template or assets/ change, rebuild the page from the last results.
    No retraining and no history entry; on failure keep serving the old page."""
    if not (OUT / "results.json").exists() or not inline.page_is_stale(
            WEB / "report.html", WEB, [ROOT / "Documentations" / "flowchart.py"]):
        return
    print("The page design changed since report.html was built: rebuilding it from results.json...")
    done = subprocess.run([sys.executable, "-u", "src/build_report.py", "--results", "outputs/results.json",
                           "--template", "report/report_template.html", "--out", "report/report.html"],
                          cwd=ROOT, capture_output=True, text=True)
    if done.returncode == 0:
        print(done.stdout.strip().splitlines()[-1])
    else:
        print(f"WARNING: rebuild failed (exit code {done.returncode}); showing the old page.\n"
              + (done.stderr or done.stdout).strip()[-800:])


def configure(argv=None, env=None, here=ROOT):
    """Parse CLI + environment and compute runtime mode (local, tunnel, or Render cloud demo)."""
    global ARGS, CSV_PATH, RENDER_HOST, EXTRA_HOSTS, ALLOW_TUNNEL, CAN_RUN, RUN_REASON, ALLOWED, DEFAULTS
    env = os.environ if env is None else env
    render_host = env.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    extra = tuple(x.strip() for x in env.get("ALLOWED_HOSTS", "").split(",") if x.strip())

    a = argparse.ArgumentParser()
    a.add_argument("--csv", default="data/arsenic_concentrations_predictor_data.csv")
    a.add_argument("--host", default="0.0.0.0" if render_host else "127.0.0.1")
    a.add_argument("--port", type=int, default=int(env.get("PORT") or 8000))
    a.add_argument("--trees", type=int, default=100)
    a.add_argument("--blocks", type=int, default=100)
    a.add_argument("--repeats", type=int, default=5, help="region layouts per run (scores get a spread)")
    a.add_argument("--allow-tunnel", action="store_true",
                   help="accept *.trycloudflare.com Host headers for a temporary defense tunnel")
    a.add_argument("--no-browser", action="store_true")
    ARGS = a.parse_args(argv)

    RENDER_HOST = render_host
    EXTRA_HOSTS = extra
    ALLOW_TUNNEL = ARGS.allow_tunnel
    CSV_PATH = find_csv(here, ARGS.csv)
    DEFAULTS = {"trees": ARGS.trees, "blocks": ARGS.blocks, "threshold": 10.0, "features": FEATURES}

    if render_host:
        CAN_RUN = False
        RUN_REASON = CLOUD_NO_RUN
        ALLOWED = run_settings.allowed_features(CSV_PATH) if CSV_PATH else list(FEATURES)
    elif CSV_PATH:
        CAN_RUN = True
        RUN_REASON = ""
        ALLOWED = run_settings.allowed_features(CSV_PATH)
    else:
        CAN_RUN = False
        RUN_REASON = f"CSV not found ({ARGS.csv}): What if? and Run history work; add the CSV to re-run."
        ALLOWED = list(FEATURES)
    return ARGS


def main():
    args = configure()
    if not CAN_RUN:
        print(f"Note: {RUN_REASON}")
    seeded = runs.seed(RUNS, OUT / "results.json", WEB / "report.html")
    if seeded:
        print(f"Saved your last results as the first history entry: {seeded.name}")
    rebuild_if_stale()

    shown_host = "localhost" if args.host == "127.0.0.1" else args.host
    url = f"http://{shown_host}:{args.port}"
    print(f"Serving {url}   (Ctrl+C to stop)")
    if ALLOW_TUNNEL:
        print("Tunnel mode enabled: accepting *.trycloudflare.com Host headers on local 127.0.0.1.")
    if not args.no_browser and not RENDER_HOST:
        webbrowser.open(f"http://localhost:{args.port}")
    try:
        ThreadingHTTPServer((args.host, args.port), H).serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
