# Arsenic RF Project: Claude guide

Random forest that predicts whether groundwater arsenic is above the WHO limit (10 ug/L),
then compares a naive random CV with a spatial CV. The gap between the two shows how much a
naive test overstates real-world accuracy. Output is a self-contained HTML report with a
risk map, metrics, a by-country table and a Philippine comparison.

Purpose: school / research work (UNVERIFIED which course; likely IT 414 Decision Support Systems).
`presentation_script.html` is a speaker script and Q&A cheat sheet for presenting it.

## Stack
- Python 3.11.9 in `.venv` (README says 3.9+ works).
- pandas, numpy, scikit-learn, matplotlib (see `requirements.txt`, only `>=` pins).
- Optional: `reverse_geocoder`, `pycountry` (area and country names). Installed in `.venv`.
- Optional: `rasterio` for `--rasters` (not in requirements, not installed).
- Server: standard library only (`http.server`). Frontend: one HTML file, inline JS/CSS, Google Fonts.
- Installed versions seen in `.venv` (2026-10-24): pandas 3.0.6, numpy 2.4.6, scikit-learn 1.9.1,
  matplotlib 3.11.2, reverse_geocoder 1.5.1, pycountry 26.2.16.
- Git: local repo on `main`, no remote (never commit the data, see `.gitignore`). unittest in `tests/`. No linter, no CI.

## Folder structure
```
well_risk_rf.py        main pipeline: load CSV, train RF, random + spatial CV, write outputs
build_report.py        injects results.json into report_template.html -> report.html
serve.py               local server on 127.0.0.1; page button runs the two scripts above
runs.py                run history helpers: archive, list_runs, run_page, seed
predict.py             what-if: Model (lazy load, reload on file change) + clean() input check
model.joblib           final model of the last button run (generated, 5.7 MB at 100 trees with leaf 30, measured 2026-11-04)
saved_predictions.py   saved what-ifs: add / load / to_csv (CSV escapes = + - @ for Excel)
run_settings.py        checks page run settings: LIMITS, allowed_features(csv header), check()
predictions.jsonl      Rex's saved predictions, append-only (user data: never overwrite or delete)
runs/<YYYY-MM-DD_HHMMSS>/   saved runs: results.json + report.html (generated, ~120 KB each)
tests/                 unittest for runs, predict, whatif_payload, saved_predictions (temp folders only)
report_template.html   page markup with placeholders; links assets/ (do not delete)
assets/report.css      all page CSS; assets/js/*.js page code, in load order (see the template's <script src>)
inline.py              inline_assets(): build_report.py and serve.py copy assets/ into the page
report.html            built page (generated)
results.json           last run's output (generated, single-line JSON)
ranked_wells.csv       rows sorted by spatial out-of-fold risk score (generated)
feature_importance.png bar chart (generated, written to the current working dir)
archive/              old outputs kept locally (git-ignored); ranked_areas_2026-10-15.csv moved here 2026-11-04
arsenic_concentrations_predictor_data.csv   input data, ~14 MB, Eawag (license note below)
groundwater_utilization_by_country.csv      joined into the by-country table
philippine_studies.json                     local studies for the comparison (hand-edited)
presentation_script.html                    speaker script + Q&A
Documentations/flowchart.py/.svg/.png/.pdf  pipeline flowchart and its generator
.venv/                                      virtual env (do not edit)
```

## How to run (PowerShell)
Setup once:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
One click: `start_server.bat` (stops only a process that runs serve.py AND answers /settings; if another
app such as EZQueue's php holds the port it warns and uses 8010-8019). Test it with `-Port 8040 -NoBrowser`.
On startup serve.py rebuilds report.html from results.json when `inline.page_is_stale()` (template/assets newer).
By hand (opens http://localhost:8000):
```powershell
python serve.py --csv arsenic_concentrations_predictor_data.csv
```
Options: `--trees 100 --blocks 100 --port 8000 --no-browser`. Stop with Ctrl+C.

Without the server (same result):
```powershell
python well_risk_rf.py --csv arsenic_concentrations_predictor_data.csv --lat Latitude --lon Longitude --target As_ppb --missing -9999 --blocks 100 --trees 100 --export-json results.json --features pet precip aridity temp aet alpha_Priestley_Taylor twi clay_topsoil pH_subsoil sand_subsoil fluvisols
python build_report.py --results results.json --template report_template.html --out report.html
```
Full run takes "a few minutes" (README; UNVERIFIED, not timed here).

## How to test
- Unit tests (stdlib, nothing to install): `python -m unittest discover tests` (24 passing 2026-10-24).
- Print check: `msedge --headless --print-to-pdf=<pdf> file:///<report.html>` (no `#` in the URL: it writes nothing).
- Smoke test = synthetic demo data (verified 2026-10-24, ~12 s with 30 trees):
```powershell
python well_risk_rf.py --demo --trees 30 --out $env:TEMP\ranked.csv --export-json $env:TEMP\results.json
```
- Run it from a temp folder (else it overwrites `feature_importance.png` here); expect spatial AUC < random AUC.
- Try serve.py in a temp copy (scripts, template, Documentations/, small CSV, `--trees 10 --port 8001`). Untested: `triage_metrics`, `spatial_blocks`.

## How to build
"Build" = `build_report.py` writes `report.html` (no bundler). It opens offline; Run/What if?/History need `serve.py`.

## Conventions
- Short scripts, argparse at top, terse names (`a`, `df`, `thr`); comments explain why. Match this style.
- Optional packages are imported lazily inside functions so the core run needs only the 4 base libs.
- Results contract: `well_risk_rf.export_results()` writes JSON keys `meta, hist, metrics,
  importance, cells, areas, hotspots, ph, countries, ph_util`. The template JS reads these.
  Change both sides together. `meta` also has `features` and `created` (runs before 2026-10-24 lack them).
- Run history: the page fetches `GET /runs`; a saved page is served at `/runs/<id>/` and shows a banner
  and a disabled Run button. Run ids must match `runs.RUN_ID`; that check is the path-traversal guard.
- Page views: every `<section class="sheet">` has `data-view` (report | whatif | history | run); the
  /*VIEWS*/ router shows one view from `location.hash` (`#/report/<section id>`, `#/whatif`, ...). New
  sections need a `data-view` and, for the Report, an `id` plus a sidebar link with `data-r`. The Report
  shows one section (pager added by views.js) unless `#rall` "Show all" is on (localStorage arsenic-report-all).
  Charts must scale to their own data (no fixed max): run settings change the numbers.
  `placeMap()` moves the single `#mapbox` between `#mapslot-data` and `#mapslot-wi`; never copy the map.
  Status bar: /*RUN*/ polls /status (1.5 s running, 10 s idle, stops after 3 failures); "new results"
  also compares the newest run's `meta.created` with this page's. `--toph` = sticky header height.
- Themes: `data-palette` (8 Draftline palettes) × `data-theme` (light/dark, absent = auto); a <head>
  script applies `localStorage` arsenic-palette/-mode before paint. Never name a color in page text
  ("blue bars"): the accent changes per palette. Print forces Paper light. Run-dependent numbers in
  static text use `<span data-m="key">` (meta key, or `pct`), filled from `DATA.meta`.
- Saved pages are snapshots: they keep the template code from the day they were built.
- What if?: `POST /predict` takes exactly the model's features as JSON numbers (4 KB max, same
  Host + `X-Requested-With: report` checks as /run). 409 = no model yet. Never load a joblib file
  that did not come from this project (pickle can run code).
- Run settings: `POST /run` takes an optional {trees, blocks, threshold, features}; `run_settings.check`
  validates against LIMITS and the CSV header, and the command list is built only from checked values
  (never add a free-text or shell path). Empty body = serve.py CLI defaults. `GET /settings` feeds the form.
- Histogram bins come from `hist_bins()` (sorted, deduped edges, so thresholds ≤ 5 work).
- Saved predictions: `POST /predictions` {values, note ≤300, source ≤120}; the server re-scores and
  records the newest run id + cutoff, and refuses (409) while a run is in progress. If a run fails after
  writing model.joblib but before archiving, that run id is one run behind (known gap).
- `results.json` key `whatif` = {features, ranges, cells}; `whatif.cells[i]` lines up with `cells[i]`
  (both grouped by `_grid`). Keep them in the same order if you touch either.
- Scores come from a class-balanced forest (they run high): show them against `best_f1_cutoff`, never as a %.
- Data quality (needs Rex's review, UNVERIFIED): `pH_subsoil` is 18.5-89.7, so it looks like pH x 10;
  `twi` (median 124) may also be scaled. The page shows raw values and labels pH as "looks like pH x 10".
- Template placeholders: `/*__DATA__*/.../*__END__*/` (inline in the template) and `<!--FLOWCHART-->`;
  `build_report.py` fills them in the output only. Edit CSS/JS in assets/, never in report.html.
  JS files are classic scripts sharing globals (R, FN, esc, ARCH...): keep the load order; no ES modules (file://).
- Report SPATIAL CV ("the honest number"); random CV is only the contrast. Seeds fixed (`random_state=0`).

## Gotchas
- **Flowchart path.** `build_report.py` imports `Documentations/flowchart.py`; if it moves, the flowchart
  is left EMPTY (warning). Each build writes `flowchart.svg` next to `report.html`.
- **Optional packages.** Without `reverse_geocoder`/`pycountry` the run finishes, but with no area names and
  an empty country table. Keep every new use of them behind `try: import ... except ImportError`.
- `well_risk_rf.py` defaults to 500 trees/20 blocks, serve.py to 100/100: say which settings gave a number.
- `reverse_geocoder` lookup runs up to 3 times per run (map, country table, PH comparison). Slow, not wrong.
- The CSV has 15 corrupted lines; `on_bad_lines="skip"` drops them. `-9999` means missing.
- Rows are grid-cell aggregates, not individual wells, despite names like `ranked_wells.csv`.
  The data has no Philippine points; the PH comparison is context only.
- `serve.py` runs commands with `cwd` = project folder; a relative `--csv` from elsewhere may fail (UNVERIFIED).
- `serve.py` binds 127.0.0.1, checks Host and needs `X-Requested-With: report` on POST. Keep these checks.
- Area names come from the nearest populated place (wrong near borders/coasts). `--use-coords` hurts spatial CV.

## Data and license
Podgorski, J., & Berg, M. (2020). Data for: Global threat of arsenic in groundwater. Eawag.
https://doi.org/10.25678/0001ZT (paper: Science 368(6493), 845-850).
No license listed: private, educational use only. Never commit or redistribute the CSV; point to the DOI.

## Rules for Claude here
- Do not overwrite `report.html`, `results.json`, `ranked_wells.csv` or the PNG with test runs (use a temp folder).
- Do not delete `report_template.html` or the data CSVs.
- Do not edit `philippine_studies.json` values without a source (DOI) from Rex.
