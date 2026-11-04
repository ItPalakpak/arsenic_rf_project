#!/usr/bin/env python3
"""
Well contamination triage with a random forest.

Goal: rank wells by probability of exceeding a safety threshold
(default: arsenic > 10 ug/L, the WHO guideline) so limited testing money
goes to the riskiest wells first.

Key idea: compare a naive random CV with a SPATIAL CV. The gap between
them shows how much a naive evaluation overstates real-world accuracy.

Usage
-----
  python well_risk_rf.py --demo                       # synthetic data, sanity check
  python well_risk_rf.py --csv wells.csv \
      --lat latitude --lon longitude --target arsenic_ugL \
      --features depth_m elevation_m                  # your own data
  # Optional: sample extra predictor rasters (GeoTIFFs in EPSG:4326) at each well
  python well_risk_rf.py --csv wells.csv --lat lat --lon lon --target as_ppb \
      --rasters soil_ph.tif elevation.tif --raster-names soil_ph elevation
"""
import argparse
import json
import pathlib
import time
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, f1_score, precision_recall_curve, roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict


# ---------------------------------------------------------------- data
def make_demo(n=3000, seed=0):
    """Synthetic wells with a spatially smooth hidden contamination field."""
    rng = np.random.default_rng(seed)
    lon = rng.uniform(90.5, 90.7, n)
    lat = rng.uniform(23.7, 23.9, n)
    x, y = (lon - lon.min()) * 100, (lat - lat.min()) * 100  # ~km-ish
    centers = rng.uniform(0, 20, (8, 2))
    field = sum(np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / 8) for cx, cy in centers)
    depth = rng.gamma(4, 15, n)
    elevation = 10 + 5 * np.sin(x / 4) + rng.normal(0, 1, n)
    ph = 6.5 + 0.8 * field + rng.normal(0, 0.3, n)
    logit = 3 * field - 0.03 * depth + 0.3 * (ph - 7) - 1.0
    arsenic = np.where(rng.random(n) < 1 / (1 + np.exp(-logit)),
                       rng.lognormal(3.5, 0.6, n), rng.lognormal(1.2, 0.8, n))
    return pd.DataFrame(dict(latitude=lat, longitude=lon, arsenic_ugL=arsenic,
                             depth_m=depth, elevation_m=elevation, soil_ph=ph))


def sample_rasters(df, lat, lon, paths, names):
    """Attach raster values at each well location (rasters must be EPSG:4326)."""
    import rasterio  # imported lazily so the demo needs no GIS stack
    coords = list(zip(df[lon], df[lat]))
    for path, name in zip(paths, names):
        with rasterio.open(path) as src:
            vals = np.array([v[0] for v in src.sample(coords)], dtype=float)
            if src.nodata is not None:
                vals[vals == src.nodata] = np.nan
        df[name] = vals
    return df


def spatial_blocks(df, lat, lon, n_blocks):
    """Cluster wells into geographic blocks; whole blocks go to train OR test."""
    lat0 = df[lat].mean()
    xy = np.c_[df[lon] * 111.32 * np.cos(np.radians(lat0)), df[lat] * 110.57]  # km
    return KMeans(n_clusters=n_blocks, n_init=10, random_state=0).fit_predict(xy)


# ------------------------------------------------------------- metrics
def triage_metrics(y, p, fracs=(0.1, 0.2)):
    out = {"ROC-AUC": roc_auc_score(y, p), "PR-AUC": average_precision_score(y, p),
           "base rate": y.mean()}
    order = np.argsort(-p)
    for f in fracs:
        k = max(1, int(len(y) * f))
        out[f"precision@top{int(f*100)}%"] = y[order[:k]].mean()
        out[f"recall@top{int(f*100)}%"] = y[order[:k]].sum() / max(1, y.sum())
    # F1 needs a cutoff for calling a place "unsafe": report the default 0.5 and the best possible cutoff
    out["F1@0.5"] = f1_score(y, (p >= 0.5).astype(int))
    pr, rc, th = precision_recall_curve(y, p)
    f1s = 2 * pr[:-1] * rc[:-1] / np.maximum(pr[:-1] + rc[:-1], 1e-12)
    j = int(np.argmax(f1s))
    out["best F1"], out["best-F1 cutoff"] = f1s[j], th[j]
    return out


def show(title, m):
    print(f"\n{title}")
    for k, v in m.items():
        print(f"  {k:<20} {v:.3f}")




# ------------------------------------------------------------ map cells
_COUNTRY_FIX = {"RU": "Russia", "IR": "Iran", "KR": "South Korea", "KP": "North Korea", "VN": "Vietnam",
                "TW": "Taiwan", "TZ": "Tanzania", "BO": "Bolivia", "VE": "Venezuela", "SY": "Syria",
                "LA": "Laos", "MD": "Moldova", "CD": "DR Congo", "CG": "Congo", "PS": "Palestine"}


def _geo(df, lat, lon):
    """Offline nearest-place lookup. Returns [(region, country_code), ...] or None if the optional
    packages (reverse_geocoder, pycountry) are missing."""
    try:
        import reverse_geocoder as rg
        import pycountry  # noqa: F401  (needed later for country names)
    except ImportError:
        print("Note: pip install reverse_geocoder pycountry to add area names to the map.")
        return None
    return [(r["admin1"], r["cc"]) for r in rg.search(list(zip(df[lat], df[lon])), mode=1)]


def _country(cc):
    if cc in _COUNTRY_FIX:
        return _COUNTRY_FIX[cc]
    import pycountry
    c = pycountry.countries.get(alpha_2=cc)
    return getattr(c, "common_name", None) or (c.name if c else cc)


def area_names(df, lat, lon):
    """'Region, Country' per row (nearest populated place), or None without the optional packages."""
    geo = _geo(df, lat, lon)
    if geo is None:
        return None
    out = []
    for a1, cc in geo:
        c = _country(cc)
        out.append(c if (not a1 or a1 == c) else a1 + ", " + c)
    return out


_UTIL_FIX = {"Russia (including Asian part)": "RU", "Dem. Rep. Congo": "CD", "Central African Rep.": "CF",
             "Dominican Rep.": "DO", "Eq. Guinea": "GQ", "S. Sudan": "SS"}


def util_by_cc(path):
    """Read the groundwater-use file: {country_code: [rural, urban]} (shares between 0 and 1)."""
    if not path or not pathlib.Path(path).exists():
        return {}
    try:
        import pycountry
    except ImportError:
        print("Note: pip install pycountry to add groundwater use to the country table.")
        return {}
    u = pd.read_csv(path, encoding="latin-1")
    out = {}
    for _, r in u.iterrows():
        name = str(r.iloc[0])
        cc = _UTIL_FIX.get(name)
        if cc is None:
            try:
                cc = pycountry.countries.lookup(name).alpha_2
            except LookupError:
                try:
                    cc = pycountry.countries.search_fuzzy(name)[0].alpha_2
                except LookupError:
                    continue
        out[cc] = [round(float(r.iloc[1]), 3), round(float(r.iloc[2]), 3)]
    return out


def country_table(df, lat, lon, target, thr, util):
    """One row per country: [name, locations, share over threshold, median, max, rural use, urban use]."""
    geo = _geo(df, lat, lon)
    if geo is None:
        return []
    d = pd.DataFrame({"cc": [g[1] for g in geo], "v": np.clip(df[target].values, 0, None)})
    rows = []
    for cc, g in d.groupby("cc"):
        rows.append([_country(cc), int(len(g)), round(float((g.v > thr).mean()), 3), round(float(g.v.median()), 2),
                     round(float(g.v.max()), 1)] + (util.get(cc) or [None, None]))
    return sorted(rows, key=lambda r: -r[1])


def _grid(df, lat, lon, cell_deg):
    """Map grid square of every row: columns gx, gy."""
    return pd.DataFrame({"gx": np.floor((df[lon].values + 180) / cell_deg).astype(int),
                         "gy": np.floor((90 - df[lat].values) / cell_deg).astype(int)})


def cells_payload(df, lat, lon, target, thr, cell_deg=2.0, min_n=30, n_top=12):
    """Summarise wells per cell_deg x cell_deg grid square for the HTML map.
    cell = [gx, gy, n, share_over_threshold, median, max, area_index, other_areas]
    Also returns the `n_top` named areas with at least `min_n` measurements, ranked by share over the threshold."""
    d = _grid(df, lat, lon, cell_deg).assign(v=np.clip(df[target].values, 0, None))
    names = area_names(df, lat, lon)
    d["area"] = names if names else ""
    areas, idx, cells = [], {}, []
    for (gx, gy), g in d.groupby(["gx", "gy"]):
        vc = g["area"].value_counts()
        top = vc.index[0]
        if top not in idx:
            idx[top] = len(areas)
            areas.append(top)
        cells.append([int(gx), int(gy), int(len(g)), round(float((g.v > thr).mean()), 2),
                      round(float(g.v.median()), 2), round(float(g.v.max()), 1), idx[top], int(len(vc) - 1)])
    hot = []
    if names:
        d["over"] = d["v"] > thr
        g = d.groupby("area").agg(n=("v", "size"), share=("over", "mean"), med=("v", "median"), mx=("v", "max")).reset_index()
        g = g[g["n"] >= min_n].sort_values(["share", "n"], ascending=False).head(n_top)
        hot = [[r.area, int(r.n), round(float(r.share), 2), round(float(r.med), 2), round(float(r.mx), 1)] for r in g.itertuples()]
    return cells, areas, hot


def whatif_payload(df, lat, lon, feats, cell_deg=2.0, oof=None):
    """Slider ranges and per-square starting values for the page's what-if panel.
    ranges[f] = [min, 1st percentile, median, 99th percentile, max]
    cells[i] = median of each feature in map square i (same order as cells_payload)
    oof[i] = median spatial out-of-fold score of square i. The final model has seen every square,
    so for a known square this is the honest score to compare with the cutoff."""
    g = _grid(df, lat, lon, cell_deg)
    keys = [g[c].values for c in ("gx", "gy")]
    q = df[feats].quantile([0, .01, .5, .99, 1])
    ranges = {f: [round(float(v), 4) for v in q[f]] for f in feats}
    med = df[feats].groupby(keys).median()
    out = {"features": list(feats), "ranges": ranges,
           "cells": [[round(float(v), 4) for v in row] for row in med.values]}
    if oof is not None:
        out["oof"] = [round(float(v), 3) for v in pd.Series(oof).groupby(keys).median().values]
    return out


def ph_comparison(df, lat, lon, target, thr, studies, radius_km=1500.0):
    """For each local study (name, lat, lon, reported shares), find the closest data set locations.
    Context only: the studies count wells, the data set counts grid-cell areas."""
    names = area_names(df, lat, lon)
    la, lo, v = df[lat].values, df[lon].values, df[target].values
    out = []
    for st in studies:
        p1, p2 = np.radians(la), np.radians(st["lat"])
        a = np.sin((p1 - p2) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lo - st["lon"]) / 2) ** 2
        d = 2 * 6371.0 * np.arcsin(np.sqrt(a))
        i = int(np.argmin(d))
        near = d <= radius_km
        areas = list(pd.Series(np.array(names)[near]).value_counts().head(3).index) if (names and near.any()) else []
        res = dict(st)
        res.update(nearest_km=int(round(float(d[i]))), nearest_area=names[i] if names else "",
                   within={"km": int(radius_km), "n": int(near.sum()),
                           "share": round(float((v[near] > thr).mean()), 2) if near.any() else None, "areas": areas})
        out.append(res)
    return out

# -------------------------------------------------------------- export
def hist_bins(values, thr):
    """[[label, count], ...] for the page's histogram. The set keeps edges increasing for thr <= 5.
    Bars include their upper edge (5-10 holds 10), matching the "> thr" label rule, so the bars from
    thr upward count exactly the places labelled unsafe."""
    edges = sorted({0, 1, 2, 5, thr, 5 * thr, 10 * thr}) + [np.inf]
    fmt = lambda v: f"{v:g}"
    labels = [f"{fmt(edges[i])}-{fmt(edges[i+1])}" for i in range(len(edges) - 2)] + [f"{fmt(edges[-2])}+"]
    bar = np.clip(np.searchsorted(edges, np.clip(values, 0, None), side="left") - 1, 0, None)  # 0 goes in the first bar
    counts = np.bincount(bar, minlength=len(labels))
    return [[l, int(c)] for l, c in zip(labels, counts)]


def run_info(csv_path):
    """Data checksum and library versions, so a changed number can be traced to a changed input."""
    import hashlib
    import platform
    import sklearn
    sha = None
    if csv_path:
        h = hashlib.sha256()
        with open(csv_path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        sha = h.hexdigest()
    return {"data_sha256": sha, "versions": {"python": platform.python_version(), "pandas": pd.__version__,
                                             "numpy": np.__version__, "scikit-learn": sklearn.__version__}}


def save_model(path, bundle):
    """Write to a temp file, then swap it in, so serve.py never loads a half-written model."""
    import os
    import joblib  # installed with scikit-learn
    tmp = pathlib.Path(str(path) + ".tmp")
    joblib.dump(bundle, tmp, compress=3)
    os.replace(tmp, path)


def target_summary(values):
    """Typical and highest measured value for the page text (negatives clipped to 0, like the histogram)."""
    v = np.clip(values, 0, None)
    return {"target_median": round(float(np.median(v)), 2), "target_max": round(float(v.max()), 1)}


def export_results(path, df, y, feats, imp, m_rand, m_sp, args, n_raw, p_sp):
    """Write everything the HTML report needs to one JSON file."""
    thr = args.threshold
    cells, areas, hot = cells_payload(df, args.lat, args.lon, args.target, thr, args.cell_deg, args.min_n)
    ph = []
    if args.studies and pathlib.Path(args.studies).exists():
        ph = ph_comparison(df, args.lat, args.lon, args.target, thr, json.load(open(args.studies)), args.compare_km)
    util = util_by_cc(args.util)
    countries = country_table(df, args.lat, args.lon, args.target, thr, util)
    pairs = [("ROC-AUC", "ROC-AUC"), ("PR-AUC", "PR-AUC"),
             ("Precision @ top 10%", "precision@top10%"), ("Recall @ top 20%", "recall@top20%")]
    out = {
        "meta": {"rows": int(len(df)), "rows_raw": int(n_raw), "positive_rate": float(y.mean()),
                 "n_features": len(feats), "threshold": thr, "trees": args.trees,
                 "blocks": args.blocks, "folds": args.folds, "cell_deg": args.cell_deg, "min_n": args.min_n, "spatial_auc": float(m_sp["ROC-AUC"]),
                 "f1_at_0.5": round(float(m_sp["F1@0.5"]), 3), "best_f1": round(float(m_sp["best F1"]), 3),
                 "best_f1_cutoff": round(float(m_sp["best-F1 cutoff"]), 3),
                 "features": list(feats), "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                 **target_summary(df[args.target].values), **run_info(args.csv)},
        "hist": hist_bins(df[args.target].values, thr),
        "metrics": [[n, round(float(m_rand[k]), 3), round(float(m_sp[k]), 3)] for n, k in pairs],
        "importance": [[k, round(float(v), 3)] for k, v in imp.items()],
        "cells": cells,
        "areas": areas,
        "hotspots": hot,
        "ph": ph,
        "countries": countries,
        "ph_util": util.get("PH"),
        "whatif": whatif_payload(df, args.lat, args.lon, feats, args.cell_deg, p_sp),
    }
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote {path} (feed it to build_report.py)")

# ---------------------------------------------------------------- main
def main():
    a = argparse.ArgumentParser()
    a.add_argument("--demo", action="store_true")
    a.add_argument("--csv")
    a.add_argument("--lat", default="latitude")
    a.add_argument("--lon", default="longitude")
    a.add_argument("--target", default="arsenic_ugL")
    a.add_argument("--threshold", type=float, default=10.0)
    a.add_argument("--features", nargs="*", default=[])
    a.add_argument("--rasters", nargs="*", default=[])
    a.add_argument("--raster-names", nargs="*", default=[])
    a.add_argument("--use-coords", action="store_true",
                   help="include lat/lon as features (usually hurts spatial generalisation)")
    a.add_argument("--missing", type=float, default=None,
                   help="sentinel for missing values, e.g. -9999 (converted to NaN and dropped)")
    a.add_argument("--blocks", type=int, default=20)
    a.add_argument("--folds", type=int, default=5)
    a.add_argument("--trees", type=int, default=500)
    a.add_argument("--studies", default=str(pathlib.Path(__file__).with_name("philippine_studies.json")),
                   help="JSON list of local studies to compare with (see philippine_studies.json)")
    a.add_argument("--compare-km", type=float, default=1500.0, help="radius for the local comparison")
    a.add_argument("--util", default=str(pathlib.Path(__file__).with_name("groundwater_utilization_by_country.csv")),
                   help="groundwater-use-by-country CSV (optional)")
    a.add_argument("--min-n", type=int, default=30, help="minimum measurements for an area to appear in the ranked list")
    a.add_argument("--cell-deg", type=float, default=2.0, help="map grid size in degrees (smaller = finer map)")
    a.add_argument("--skip-random", action="store_true", help="skip the naive random CV (saves time)")
    a.add_argument("--out", default="ranked_wells.csv")
    a.add_argument("--export-json", default=None, help="write results for build_report.py (needs random CV)")
    a.add_argument("--model", default=None, help="save the final model for what-if predictions, e.g. model.joblib")
    args = a.parse_args()
    if args.export_json and args.skip_random:
        a.error("--export-json needs the random CV; drop --skip-random")

    if args.demo:
        df = make_demo()
        args.features = ["depth_m", "elevation_m", "soil_ph"]
    elif args.csv:
        df = pd.read_csv(args.csv, on_bad_lines="skip")  # skips corrupted lines (the Eawag file has 15)
    else:
        a.error("pass --demo or --csv")

    if args.rasters:
        names = args.raster_names or [f"raster{i}" for i in range(len(args.rasters))]
        df = sample_rasters(df, args.lat, args.lon, args.rasters, names)
        args.features += names

    feats = list(args.features) + ([args.lat, args.lon] if args.use_coords else [])
    if not feats:
        a.error("no features: pass --features and/or --rasters")

    n_raw = len(df)
    if args.missing is not None:
        df = df.replace(args.missing, np.nan)
    df = df.dropna(subset=[args.lat, args.lon, args.target] + feats).reset_index(drop=True)
    y = (df[args.target] > args.threshold).astype(int).values
    X = df[feats]
    print(f"{len(df)} wells, {y.mean():.1%} above {args.threshold} threshold, "
          f"{len(feats)} features: {feats}")
    if y.sum() < 20 or (1 - y).sum() < 20:
        print("WARNING: very few positives or negatives; results will be unreliable.")

    rf = RandomForestClassifier(n_estimators=args.trees, min_samples_leaf=3, max_features="sqrt",
                                class_weight="balanced_subsample", n_jobs=-1, random_state=0)

    # 1) naive random CV (optimistic because neighbouring wells leak information)
    if not args.skip_random:
        p_rand = cross_val_predict(rf, X, y, cv=StratifiedKFold(args.folds, shuffle=True, random_state=0),
                                   method="predict_proba")[:, 1]
        m_rand = triage_metrics(y, p_rand)
        show("NAIVE random CV (overstated)", m_rand)

    # 2) spatial CV (the honest number)
    groups = spatial_blocks(df, args.lat, args.lon, args.blocks)
    p_sp = cross_val_predict(rf, X, y, groups=groups, cv=GroupKFold(args.folds),
                             method="predict_proba")[:, 1]
    m_sp = triage_metrics(y, p_sp)
    show("SPATIAL CV (use this one)", m_sp)

    # final model + importances
    rf.fit(X, y)
    imp = pd.Series(rf.feature_importances_, index=feats).sort_values(ascending=False)
    print("\nFeature importance (impurity-based; treat as a rough guide):")
    print(imp.round(3).to_string())
    if args.model:
        save_model(args.model, {"model": rf, "features": feats})
        print(f"Wrote {args.model} (used by serve.py for what-if predictions)")

    # ranked testing list using out-of-fold spatial predictions
    out = df.assign(risk_score=p_sp, above_threshold=y).sort_values("risk_score", ascending=False)
    out.to_csv(args.out, index=False)
    print(f"\nWrote testing-priority list to {args.out}")
    if args.export_json:
        export_results(args.export_json, df, y, feats, imp, m_rand, m_sp, args, n_raw, p_sp)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        ax = imp.iloc[::-1].plot.barh(figsize=(6, 3 + 0.25 * len(imp)))
        ax.set_xlabel("importance")
        plt.tight_layout()
        plt.savefig("feature_importance.png", dpi=150)
        print("Wrote feature_importance.png")
    except Exception as e:  # plotting is optional
        print("Skipped plot:", e)


if __name__ == "__main__":
    main()
