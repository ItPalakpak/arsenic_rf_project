#!/usr/bin/env python3
"""
Local server for the arsenic report. One click on "Run experiment" in the page
runs well_risk_rf.py, then build_report.py, then reloads the page with new results.

  python serve.py --csv arsenic_concentrations_predictor_data.csv
  (opens http://localhost:8000)

Standard library only. Binds to 127.0.0.1, so it is reachable only from your
own computer. The button may send run settings; run_settings.py checks them and the
command is built only from checked values, as a list (no shell).
Keep serve.py, well_risk_rf.py, build_report.py, report_template.html, assets/ and the
CSV in the same folder.
"""
import argparse
import json
import pathlib
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import inline
import predict
import run_settings
import runs
import saved_predictions

HERE = pathlib.Path(__file__).resolve().parent
RUNS = HERE / "runs"
MODEL = predict.Model(HERE / "model.joblib")
PREDS = HERE / "predictions.jsonl"
MODEL_LOCK = threading.Lock()  # one load at a time when several requests arrive together
MAX_BODY = 4096
FEATURES = ("pet precip aridity temp aet alpha_Priestley_Taylor twi "
            "clay_topsoil pH_subsoil sand_subsoil fluvisols").split()

a = argparse.ArgumentParser()
a.add_argument("--csv", default="arsenic_concentrations_predictor_data.csv")
a.add_argument("--port", type=int, default=8000)
a.add_argument("--trees", type=int, default=100)
a.add_argument("--blocks", type=int, default=100)
a.add_argument("--repeats", type=int, default=5, help="region layouts per run (scores get a spread)")
a.add_argument("--no-browser", action="store_true")
args = a.parse_args()

if not (HERE / args.csv).exists() and not pathlib.Path(args.csv).exists():
    sys.exit(f"CSV not found: {args.csv}. Put it next to serve.py or pass --csv PATH.")
ALLOWED = run_settings.allowed_features(HERE / args.csv if (HERE / args.csv).exists() else args.csv)
DEFAULTS = {"trees": args.trees, "blocks": args.blocks, "threshold": 10.0, "features": FEATURES}

STATE = {"state": "idle", "log": [], "started": None, "step": ""}
LOCK = threading.Lock()


def log(line):
    with LOCK:
        STATE["log"] = (STATE["log"] + [line])[-200:]


OUTPUTS = ["results.json", "model.joblib", "ranked_wells.csv", "report.html"]  # swapped in together


def commands(s):
    """The two steps of a run; `s` is the output of run_settings.check(). Both write staged files
    (results.new.json, ...); pipeline() swaps them in only when both steps succeed."""
    py, st = sys.executable, runs.staged
    return [
        ("training", [py, "-u", "well_risk_rf.py", "--csv", args.csv, "--lat", "Latitude",
                      "--lon", "Longitude", "--target", "As_ppb", "--missing", "-9999",
                      "--blocks", str(s["blocks"]), "--trees", str(s["trees"]), "--threshold", str(s["threshold"]),
                      "--repeats", str(args.repeats), "--export-json", st("results.json"),
                      "--model", st("model.joblib"), "--out", st("ranked_wells.csv"), "--features", *s["features"]]),
        ("building report", [py, "-u", "build_report.py", "--results", st("results.json"),
                             "--template", "report_template.html", "--out", st("report.html")]),
    ]


def pipeline(s):
    log(f"settings: {s['trees']} trees, {s['blocks']} regions, threshold {s['threshold']:g} µg/L, "
        f"{len(s['features'])} clues")
    try:
        for name, cmd in commands(s):
            with LOCK:
                STATE["step"] = name
            log(f"--- {name} ---")
            p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in p.stdout:
                log(line.rstrip())
            if p.wait() != 0:
                raise RuntimeError(f"{name} failed (exit code {p.returncode}); the last good results are kept")
        with MODEL_LOCK:  # no What if? load while the model file is swapped
            runs.promote(HERE, OUTPUTS)
        log(f"Saved run to {runs.archive(RUNS, HERE / 'results.json', HERE / 'report.html')}")
        with LOCK:
            STATE["state"] = "done"
    except Exception as e:  # report to the page instead of dying silently
        log(f"ERROR: {e}")
        with LOCK:
            STATE["state"] = "error"


def snapshot():
    with LOCK:
        s = dict(STATE)
    s["elapsed"] = int(time.time() - s["started"]) if s["started"] and s["state"] == "running" else 0
    s.pop("started")
    return s


class H(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code, body, ctype="application/json", extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self):
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, '{"error":"bad host"}')
        if self.path in ("/", "/report.html"):
            page = HERE / "report.html"
            if page.exists():
                return self._send(200, page.read_bytes(), "text/html")
            # before the first run (e.g. a fresh clone) show the template, with its assets/ inlined
            tpl = (HERE / "report_template.html").read_text(encoding="utf-8")
            return self._send(200, inline.inline_assets(tpl, HERE), "text/html")
        if self.path == "/status":
            return self._send(200, json.dumps(snapshot()))
        if self.path == "/settings":
            return self._send(200, json.dumps({"limits": run_settings.LIMITS, "allowed": ALLOWED,
                                               "defaults": DEFAULTS}))
        if self.path == "/runs":
            return self._send(200, json.dumps(runs.list_runs(RUNS)))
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
        self._send(404, '{"error":"not found"}')

    def do_POST(self):
        # The custom header forces a CORS preflight for other websites, which we never allow.
        if not self._host_ok() or self.headers.get("X-Requested-With") != "report":
            return self._send(403, '{"error":"forbidden"}')
        if self.path in ("/predict", "/predictions"):
            return self._predict(save=self.path == "/predictions")
        if self.path == "/predictions/hide":
            return self._small_write(lambda b: saved_predictions.hide(PREDS, b.get("line")))
        if self.path.startswith("/runs/") and self.path.endswith("/note"):
            rid = self.path[len("/runs/"):-len("/note")]
            return self._small_write(lambda b: runs.set_note(RUNS, rid, b.get("note")))
        if self.path != "/run":
            return self._send(404, '{"error":"not found"}')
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

    def _body(self):
        """Parsed JSON body, or None when there is none. Raises ValueError if too large or not JSON."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("bad Content-Length")
        if n <= 0:
            return None
        if n > MAX_BODY:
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
            return self._send(409, '{"error":"no model yet: click Run experiment once"}')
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


seeded = runs.seed(RUNS, HERE / "results.json", HERE / "report.html")
if seeded:
    print(f"Saved your last results as the first history entry: {seeded.name}")


def rebuild_if_stale():
    """After a template or assets/ change, rebuild the page from the last results.
    No retraining and no history entry; on failure keep serving the old page."""
    if not (HERE / "results.json").exists() or not inline.page_is_stale(HERE / "report.html", HERE):
        return
    print("The page design changed since report.html was built: rebuilding it from results.json...")
    done = subprocess.run([sys.executable, "-u", "build_report.py", "--results", "results.json",
                           "--template", "report_template.html", "--out", "report.html"],
                          cwd=HERE, capture_output=True, text=True)
    if done.returncode == 0:
        print(done.stdout.strip().splitlines()[-1])
    else:
        print(f"WARNING: rebuild failed (exit code {done.returncode}); showing the old page.\n"
              + (done.stderr or done.stdout).strip()[-800:])


rebuild_if_stale()

url = f"http://localhost:{args.port}"
print(f"Serving {url}   (Ctrl+C to stop)")
if not args.no_browser:
    webbrowser.open(url)
try:
    ThreadingHTTPServer(("127.0.0.1", args.port), H).serve_forever()
except KeyboardInterrupt:
    print("\nStopped.")
