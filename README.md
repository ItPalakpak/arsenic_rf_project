# Arsenic risk map: random forest experiment

Predicts whether groundwater arsenic exceeds the WHO limit (10 ug/L) and compares
a naive random split with a spatial split. A button in the HTML page re-runs the
whole pipeline.

## Setup (once)
Needs Python 3.9 or newer.

    python -m venv .venv
    # Windows:      .venv\Scripts\activate
    # macOS/Linux:  source .venv/bin/activate
    pip install -r requirements.txt

## Map area names (optional)
`pip install -r requirements.txt` also installs `reverse_geocoder` and `pycountry`, which add
area names to the map hover box. The lookup is offline (nearest populated place), so names can
be off near borders and coasts. Without them the map still works, with coordinates only.
Use `--cell-deg 3` on `src/well_risk_rf.py` for a coarser map (default 2 degrees).
The same packages power the ranked "Highest-risk areas" list under the map. Use `--min-n 50` to
require more measurements per area (default 30).

## Flowchart
The Method section of the page shows the full pipeline as a flowchart, with buttons to download it as
SVG (sharp at any size) or PNG. Ready-made copies are `Documentations/flowchart.svg`, `.png` and `.pdf`.
`Documentations/flowchart.py` redraws it from `results.json` (trees, regions, folds, rows), and `src/build_report.py`
runs it automatically, so the chart always matches your last run. Each build also writes a fresh `flowchart.svg`
next to `report/report.html`. The download buttons work in the local page only.

## By-country table
The page's sortable "By country" table joins the results with `data/groundwater_utilization_by_country.csv`
(the second file from the Eawag package; same license note as the main data). Pass `--util PATH` to use
another file. Country names are matched automatically; countries missing from that file show a dash.

## Philippine comparison
`data/philippine_studies.json` lists local well studies (location, reported shares, source). The page
shows them beside the closest locations in the data set. To add a study, copy an entry and fill in
its coordinates and reported shares. This is context only, not a test of the model.

## Published Eawag map (optional)
Eawag's own probability map can be compared with this model. Download `maps.zip` (about 4 GB) from
https://opendata.eawag.ch/dataset/global-threat-of-arsenic-in-groundwater, then put
`maps/probability_arsenic_gt_10ppb.tif` from it at `data/external/eawag/probability_arsenic_gt_10ppb.tif`
(`data/external/` is git-ignored; same license note as the data). Install `rasterio` (in requirements.txt).
The next run then adds: a "Eawag's published map" view on the map, its probability at each Philippine
study site, and an agreement summary under Results. Without the file, runs work as before.

## Page layout
The four steps of the main path are at the top of every page: **1 Data, 2 Run the model, 3 Results,
4 Export**. The current step is raised and the next one has a dashed outline. While a run is going, step 2
counts the seconds; when results are new, step 3 says so.

The switch beside the title splits the page into the **Report** (Overview to People) and the **Lab** (Run the
model, What if?, Run history). Each section has its own link, e.g. `http://localhost:8000/#/report/method`
or `#/whatif`, so Back/Forward and bookmarks work. On screens narrower than 1000 px the sidebar opens
from the "Menu" button.

The Report shows one section at a time, like slides: use the **← Previous / Next →** buttons at the
bottom, the sidebar, or the left/right arrow keys. Tick **"Show all on one page"** in the sidebar to read
it as one long page instead (handy for Ctrl+F, which only searches what is on screen). Printing always
prints the whole Report, whichever you use.
The status bar under the top strip shows the run you are looking at (AUC, date, settings, locations used)
and the server state: Ready, Running, New results ready (with Reload), Last run failed, or Offline.
The world map appears inside What if? (click a square to load it) and moves back to Data in the Report.

**Themes.** The "Theme" button opens a panel with a mode (Auto follows your computer, or Light / Dark)
and eight color themes from the Draftline design system: Paper, Blueprint, Moss, Rosewood, Graphite,
Iris, Ocean and Citrus. Your choice is saved in this browser only. Printing always uses Paper light,
so the printout stays readable whatever theme you use on screen.

## Start or restart with one click
Double-click **`start_server.bat`** (or pin a shortcut to it on your desktop). It:
- stops this app's old `src/serve.py` if one is already running, then starts a fresh one (a restart);
- uses the project's `.venv`, so there is nothing to activate;
- opens your browser on the page.

Close its window (or press Ctrl+C in it) to stop the server.

When the server starts, it checks whether the page design (`report/report_template.html` or `report/assets/`)
changed since `report/report.html` was built. If so, it rebuilds the page from your last `outputs/results.json`
in a few seconds: no retraining and no new history entry. If that rebuild fails, the window shows
a WARNING and the old page is served.

If another program already uses port 8000 (for example EZQueue's backend), it is never stopped: the
window shows a yellow WARNING and the report starts on the next free port (8010-8019) instead. Only a
process that is `serve.py` *and* answers like this app is ever stopped.

## Run with the button (by hand)
    python src/serve.py --csv data/arsenic_concentrations_predictor_data.csv

Your browser opens http://localhost:8000. Click "Run the model". The log streams
in the page, then it reloads with new results. Stop the server with Ctrl+C.
Options: --trees 300  --blocks 100  --port 8000  --no-browser (these become the page's defaults)

Use "Run settings" under the button to change a run from the page: trees (10-300), regions (10-300),
threshold (1-100 µg/L) and which of the 51 clues to use. The server checks every value and refuses a
run with bad settings. The form opens with the settings of the latest run. More trees means a bigger
model (about 0.06 MB per tree) and a longer run. Scores are only comparable between runs with the
same threshold.

## Run history
Every run started with the button is saved to `outputs/runs/<date_time>/` (results.json + report.html,
about 120 KB per run). The first time serve.py starts, it also saves your existing results as
the first entry. The "Run history" section of the page lists the saved runs: pick two to compare
their settings, scores and clue importance, or open a saved run's full page. History works only
through serve.py. To remove a run, move its folder out of `outputs/runs/`. Type a note for run B and click
"Save note" to record what you changed; it is saved as `outputs/runs/<id>/note.txt`.

The Export box has all runs (Excel (CSV), PDF, JSON) and the comparison on screen (Excel (CSV), PDF). The PDFs
hold the same rows and columns as the CSV files, laid out as a report with page numbers; wide tables are split
into named parts. They need the `reportlab` package from requirements.txt.

## What if?
Each button run also saves the final model to `outputs/model.joblib` (about 6 MB with 100 trees; only
the latest is kept). The page's "What if?" section has one slider per clue: move them, or click a
square on the map (or pick an area from the list, which works with the keyboard) to load that area's
typical values, and the risk score updates right away. Next to it is a calibrated chance: a curve fitted
on the region-test scores turns the score into a chance that is right on average (not per area).
Compare the score with the red cutoff line, not with 50%: unsafe places got extra weight in training,
which shifts every score, so it is a ranking score, not a % chance. The final model has already seen
every map square, so for a square the page also shows its "tested score" (from the models that never
saw its region): use that one for known places. A red slider value means few real places look like that.
What if? works only through serve.py, and only on the latest page (not on saved runs).

To keep a prediction, type a note and click "Save this prediction". Saved predictions are listed
under the sliders (newest first) with their score, the cutoff and the run whose model made them;
"Load" puts the values back into the sliders, and the Export buttons below the list save them all as Excel (CSV) or PDF.
They are stored in `outputs/predictions.jsonl` (one line each). "Hide" takes one off the list and the exports by
adding a `{"hide": <line>}` marker; the prediction itself stays in the file. Delete the marker line to
bring it back.

## Run without the server (same result)
    python src/well_risk_rf.py --csv data/arsenic_concentrations_predictor_data.csv --lat Latitude --lon Longitude --target As_ppb --missing -9999 --blocks 100 --trees 100 --export-json outputs/results.json --model outputs/model.joblib --out outputs/ranked_wells.csv --features pet precip aridity temp aet alpha_Priestley_Taylor twi clay_topsoil pH_subsoil sand_subsoil fluvisols
    python src/build_report.py --archive outputs/runs

(`build_report.py` defaults to outputs/results.json, report/report_template.html and report/report.html.)
Then open report/report.html in a browser. (The button and the history work only via serve.py.)
Leave out `--archive outputs/runs` if you do not want this run saved to the history.

## Tests
    python -m unittest discover tests

## Folder layout
```
src/             Python code: training pipeline, report build, local server and helpers
data/            Input data: the Eawag CSVs (not committed), philippine_studies.json, external/
outputs/         What a run writes: results.json, model.joblib, ranked_wells.csv,
                 feature_importance.png, runs/ (history), predictions.jsonl (your saved predictions)
report/          The page: report_template.html, assets/ (CSS + JS), built report.html, flowchart.svg
Documentations/  Write-ups, flowchart generator, experiment notes, presentation script
tests/           unittest suite
start_server.bat / start_tunnel.bat, render.yaml, requirements*.txt   launchers and deploy config (project root)
```
Run every command from the project folder.

## Files
| File | Purpose |
|---|---|
| src/serve.py | Local server; the page's button runs the pipeline through it |
| src/well_risk_rf.py | Trains the random forest, runs random and spatial CV, writes results.json |
| src/build_report.py | Injects results.json into the HTML template; `--archive outputs/runs` saves the run |
| src/runs.py | Saves, lists and finds runs in the history |
| src/predict.py | Loads model.joblib and scores one location for "What if?" |
| src/saved_predictions.py | Saves, lists and exports saved what-if predictions |
| src/pdf_export.py | Makes the PDF versions of the CSV exports (reportlab) |
| src/run_settings.py | Checks run settings sent by the page before a run starts |
| src/inline.py | Puts the report/assets/ files into the page, so report.html stays one self-contained file |
| src/experiments.py | Extra spatial-CV experiments; writes Documentations/experiments.md |
| outputs/model.joblib | Final model from the last run (generated) |
| outputs/results.json | Output of the last run |
| outputs/ranked_wells.csv, outputs/feature_importance.png | Ranked rows and importance chart of the last run (generated, not committed) |
| outputs/predictions.jsonl | Your saved predictions (created on first save) |
| outputs/runs/ | Saved runs, one folder each (created on first use) |
| outputs/archive/ | Old outputs kept locally (not committed) |
| tests/ | Tests for run history, what-if and saved predictions (standard library unittest) |
| Documentations/flowchart.py / .svg / .png / .pdf | The pipeline flowchart and its generator |
| report/report_template.html | The page markup (do not delete: it is the template) |
| report/assets/report.css, report/assets/js/*.js | The page's styles and code; build_report.py copies them into report.html |
| report/report.html | Built page, from a previous run |
| start_server.bat / start_server.ps1 | Double-click launcher: (re)starts src/serve.py safely |
| data/arsenic_concentrations_predictor_data.csv | Input data (see below) |
| data/groundwater_utilization_by_country.csv | Share of municipal water from unmanaged groundwater, rural and urban, per country (UNICEF/WHO JMP, or FAO AQUASTAT) |
| data/philippine_studies.json | Local studies used in the Philippine comparison (editable) |
| Documentations/presentation_script.html | Speaker script and Q&A cheat sheet |
| requirements.txt | Python packages |

## Notes
- The full run (100 trees, 5-fold, two CV schemes) takes a few minutes. Fewer trees is faster.
- The CSV has 15 corrupted lines; the script skips them automatically.
- Rows are grid-cell aggregates, not individual wells. The data has no Philippine points.

## Data source and license
Podgorski, J., & Berg, M. (2020). Data for: Global threat of arsenic in groundwater
(Version 1.0). Eawag. https://doi.org/10.25678/0001ZT
Paper: Science 368(6493), 845-850.
The repository lists no license, so the data is used for private, educational purposes
only. Do not redistribute the CSV; point people to the DOI.
