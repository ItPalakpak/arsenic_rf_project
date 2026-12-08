#!/usr/bin/env python3
"""
Inject the results of well_risk_rf.py into the HTML report.

  python src/well_risk_rf.py ... --export-json outputs/results.json
  python src/build_report.py --results outputs/results.json --template report/report_template.html --out report/report.html

With no arguments it uses those default paths (from any working folder).
Open report/report.html in any browser (keep report/assets/ next to it), or serve it via src/serve.py.
Pass --inline to copy assets/ directly into report.html as a single file.
The template keeps its placeholder, so you can re-run this as often as you like.
"""
import argparse
import json
import pathlib
import re

import inline

ROOT = pathlib.Path(__file__).resolve().parent.parent  # project folder (this file is in src/)

a = argparse.ArgumentParser()
a.add_argument("--results", default=str(ROOT / "outputs" / "results.json"))
a.add_argument("--template", default=str(ROOT / "report" / "report_template.html"))
a.add_argument("--out", default=str(ROOT / "report" / "report.html"))
a.add_argument("--inline", action="store_true", help="inline assets/ into the HTML instead of linking them")
a.add_argument("--archive", default=None, help="also save this run to the history folder, e.g. outputs/runs")
args = a.parse_args()

data = json.loads(pathlib.Path(args.results).read_text(encoding="utf-8"))
html = pathlib.Path(args.template).read_text(encoding="utf-8")
if args.inline:
    html = inline.inline_assets(html, pathlib.Path(args.template).resolve().parent)

pattern = re.compile(r"/\*__DATA__\*/.*?/\*__END__\*/", re.S)
if not pattern.search(html):
    raise SystemExit("Placeholder /*__DATA__*/.../*__END__*/ not found in the template.")

# redraw the flowchart so it matches this run (trees, regions, rows); also save a document-ready SVG
try:
    import sys
    sys.path.insert(0, str(ROOT / "Documentations"))
    import flowchart
    meta = data["meta"]
    html = re.sub(r"<!--FLOWCHART-->.*?<!--/FLOWCHART-->", lambda m: "<!--FLOWCHART-->" + flowchart.make_svg(meta, "css") + "<!--/FLOWCHART-->", html, flags=re.S)
    pathlib.Path(args.out).with_name("flowchart.svg").write_text(flowchart.make_svg(meta, "light"), encoding="utf-8")
except ImportError as e:
    print(f"Warning: flowchart not redrawn ({e}); expected Documentations/flowchart.py")

payload = "/*__DATA__*/" + json.dumps(data, separators=(",", ":")) + "/*__END__*/"
html = pattern.sub(lambda m: payload, html)  # lambda avoids regex escape surprises
pathlib.Path(args.out).write_text(html, encoding="utf-8")
print(f"Wrote {args.out}: {data['meta']['rows']:,} rows, spatial ROC-AUC {data['meta']['spatial_auc']:.3f}")

if args.archive:
    import runs
    print(f"Saved run to {runs.archive(args.archive, args.results, args.out)}")
