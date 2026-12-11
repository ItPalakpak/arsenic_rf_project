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
  python src/well_risk_rf.py --demo                    # synthetic data, sanity check
  python src/well_risk_rf.py --csv wells.csv \
      --lat latitude --lon longitude --target arsenic_ugL \
      --features depth_m elevation_m                  # your own data
  # Optional: sample extra predictor rasters (GeoTIFFs in EPSG:4326) at each well
  python src/well_risk_rf.py --csv wells.csv --lat lat --lon lon --target as_ppb \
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

ROOT = pathlib.Path(__file__).resolve().parent.parent  # project folder (this file is in src/)
DATA = ROOT / "data"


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


def spatial_blocks(df, lat, lon, n_blocks, seed=0):
    """Cluster wells into geographic blocks; whole blocks go to train OR test.
    Points go on a sphere (x, y, z in km), so distances hold at every latitude and across the date line."""
    la, lo = np.radians(df[lat].values), np.radians(df[lon].values)
    xyz = 6371.0 * np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]
    return KMeans(n_clusters=n_blocks, n_init=10, random_state=seed).fit_predict(xyz)


def load_studies(path):
    """Local studies for the Philippine comparison ([] if the file is missing). UTF-8, so names like Parañaque work."""
    if not path or not pathlib.Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def drop_buffer(coords, tr, te, km):
    """Training rows closer than `km` to any test row, removed: closes the leak at region edges."""
    from sklearn.neighbors import BallTree
    d, _ = BallTree(np.radians(coords[te]), metric="haversine").query(np.radians(coords[tr]), k=1)
    return tr[d[:, 0] * 6371.0 > km]


def spatial_cv(model, X, y, groups, folds, coords=None, buffer_km=0.0, perm=False):
    """Out-of-fold scores with whole regions held out. Returns (scores, test folds, permutation drops or None).
    Permutation importance: how much ROC-AUC falls on the test regions when one clue is shuffled."""
    from sklearn.base import clone
    p, tests, drops = np.zeros(len(y)), [], []
    for tr, te in GroupKFold(folds).split(X, y, groups):
        if buffer_km > 0:
            tr = drop_buffer(coords, tr, te, buffer_km)
        m = clone(model).fit(X.iloc[tr], y[tr])
        p[te] = m.predict_proba(X.iloc[te])[:, 1]
        tests.append(te)
        if perm and 0 < y[te].sum() < len(te):
            from sklearn.inspection import permutation_importance
            drops.append(permutation_importance(m, X.iloc[te], y[te], scoring="roc_auc", n_repeats=2,
                                                random_state=0).importances_mean)
    return p, tests, (np.array(drops) if perm else None)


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
    out["best F1"], out["best-F1 cutoff"] = best_cutoff(y, p)
    return out


def best_cutoff(y, p):
    """(best F1, its cutoff). Chosen while looking at the answers, so the F1 is optimistic."""
    pr, rc, th = precision_recall_curve(y, p)
    f1s = 2 * pr[:-1] * rc[:-1] / np.maximum(pr[:-1] + rc[:-1], 1e-12)
    j = int(np.argmax(f1s))
    return float(f1s[j]), float(th[j])


def honest_f1(y, p, tests):
    """F1 when each test fold uses the cutoff that was best on the OTHER folds: the cutoff never sees its answers."""
    pred = np.zeros(len(y), dtype=int)
    cuts = []
    for te in tests:
        rest = np.setdiff1d(np.arange(len(y)), te)
        c = best_cutoff(y[rest], p[rest])[1]
        pred[te] = p[te] >= c
        cuts.append(c)
    return float(f1_score(y, pred)), float(np.median(cuts))


def budget_table(y, p, step=5):
    """[[% tested, places tested, unsafe found following the ranking, unsafe found picking at random]]."""
    found = np.concatenate([[0], np.cumsum(y[np.argsort(-p)])])
    rows = []
    for pct in range(0, 101, step):
        k = int(round(len(y) * pct / 100))
        rows.append([pct, k, int(found[k]), int(round(y.sum() * pct / 100))])
    return rows


def baselines(X, y, groups, folds, m_rf):
    """Simpler models on the same region folds: [[name, ROC-AUC, PR-AUC, precision@top10%, recall@top20%]]."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier
    keys = ("ROC-AUC", "PR-AUC", "precision@top10%", "recall@top20%")
    row = lambda name, m: [name] + [round(float(m[k]), 3) for k in keys]
    models = [("Gradient boosting", HistGradientBoostingClassifier(class_weight="balanced", random_state=0)),
              ("Logistic regression", make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000))),
              # two single trees: a pruned one (at least 300 places per leaf, the best single tree on the region
              # test in Documentations/experiments_panel.md) and an unpruned one, which memorises its training data
              ("Single decision tree, pruned", DecisionTreeClassifier(min_samples_leaf=300, class_weight="balanced", random_state=0)),
              ("Single decision tree, unpruned", DecisionTreeClassifier(min_samples_leaf=3, class_weight="balanced", random_state=0))]
    out = [row("Random forest", m_rf)]
    for name, model in models:
        p = cross_val_predict(model, X, y, groups=groups, cv=GroupKFold(folds), method="predict_proba")[:, 1]
        out.append(row(name, triage_metrics(y, p)))
        print(f"  baseline {name:<22} ROC-AUC {out[-1][1]:.3f}")
    br = round(float(y.mean()), 3)
    out.append(["Random picking", 0.5, br, br, 0.2])
    return out


def show(title, m):
    print(f"\n{title}")
    for k, v in m.items():
        print(f"  {k:<20} {v:.3f}")




# ------------------------------------------------------------ map cells
_COUNTRY_FIX = {"RU": "Russia", "IR": "Iran", "KR": "South Korea", "KP": "North Korea", "VN": "Vietnam",
                "TW": "Taiwan", "TZ": "Tanzania", "BO": "Bolivia", "VE": "Venezuela", "SY": "Syria",
                "LA": "Laos", "MD": "Moldova", "CD": "DR Congo", "CG": "Congo", "PS": "Palestine"}


_GEO_CACHE = {}


def _geo(df, lat, lon):
    """Offline nearest-place lookup. Returns [(region, country_code), ...] or None if the optional
    packages (reverse_geocoder, pycountry) are missing. Cached: the map, country table and
    Philippine comparison all ask for the same rows."""
    key = (hash(df[lat].values.tobytes()), hash(df[lon].values.tobytes()))
    if key not in _GEO_CACHE:
        try:
            import reverse_geocoder as rg
            import pycountry  # noqa: F401  (needed later for country names)
        except ImportError:
            print("Note: pip install reverse_geocoder pycountry to add area names to the map.")
            _GEO_CACHE[key] = None
        else:
            _GEO_CACHE[key] = [(r["admin1"], r["cc"]) for r in rg.search(list(zip(df[lat], df[lon])), mode=1)]
    return _GEO_CACHE[key]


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


def whatif_payload(df, lat, lon, feats, cell_deg=2.0, oof=None, oof_chance=None):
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
    if oof_chance is not None:  # mean, not median: the share of a square's places expected to be unsafe
        out["oof_chance"] = [round(float(v), 3) for v in pd.Series(oof_chance).groupby(keys).mean().values]
    return out


def sample_published(path, lats, lons):
    """Values of a published map (GeoTIFF in latitude/longitude) at each point; NaN for no data or
    outside the map. None if the file or rasterio is missing (rasterio is optional)."""
    if not path or not pathlib.Path(path).exists():
        return None
    try:
        import rasterio
    except ImportError:
        print("Note: pip install rasterio to compare with the published map.")
        return None
    with rasterio.open(path) as src:
        if src.crs and src.crs.to_epsg() != 4326:
            raise ValueError(f"{path}: expected latitude/longitude (EPSG:4326), got {src.crs}")
        b = src.bounds
        lats, lons = np.asarray(lats, float), np.asarray(lons, float)
        inside = (lons >= b.left) & (lons < b.right) & (lats > b.bottom) & (lats <= b.top)
        v = np.full(len(lats), np.nan)
        if inside.any():
            # masked = the map's no-data value
            v[inside] = [s.astype(float).filled(np.nan)[0] for s in src.sample(zip(lons[inside], lats[inside]), masked=True)]
    return v


def published_comparison(y, score, chance, pub):
    """How our region-test results line up with the published probability map at the same places.
    The published model was trained on these very places, so its ROC-AUC here is not a fair contest."""
    from scipy.stats import spearmanr
    ok = ~np.isnan(pub)
    y, score, chance, pub = y[ok], score[ok], chance[ok], pub[ok]
    k = max(1, int(len(y) * .1))
    ours, theirs = set(np.argsort(-score)[:k]), set(np.argsort(-pub)[:k])
    return {"n": int(ok.sum()), "spearman": round(float(spearmanr(score, pub)[0]), 3),
            "top10_overlap": round(len(ours & theirs) / k, 3),
            "mean_abs_diff": round(float(np.abs(chance - pub).mean()), 3),
            "mean_ours": round(float(chance.mean()), 3), "mean_published": round(float(pub.mean()), 3),
            "auc_published": round(float(roc_auc_score(y, pub)), 3) if 0 < y.sum() < len(y) else None}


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


def errors_payload(df, lat, lon, y, p, cutoff, cell_deg=2.0):
    """Where the model is wrong, per map square (same order as cells_payload), at `cutoff`:
    [[unsafe places, unsafe places missed, safe places flagged], ...]. Uses out-of-fold scores."""
    flag = p >= cutoff
    d = _grid(df, lat, lon, cell_deg).assign(u=y == 1, miss=(y == 1) & ~flag, fa=(y == 0) & flag)
    g = d.groupby(["gx", "gy"])[["u", "miss", "fa"]].sum()
    return [[int(v) for v in row] for row in g.values]


def example_tree(X, y, depth=3, leaf=300):
    """One small decision tree fitted on all places, to show what each tree in the forest does.
    Nodes in sklearn order: {f: clue or None for a leaf, t: cutoff, n: places, unsafe: real (unweighted) share
    of unsafe places, l/r: child indexes (-1 for a leaf)}. 'yes' (clue <= cutoff) goes left."""
    from sklearn.tree import DecisionTreeClassifier
    m = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=leaf, class_weight="balanced", random_state=0).fit(X, y)
    t, path = m.tree_, m.decision_path(X)
    n = np.asarray(path.sum(axis=0)).ravel()
    u = np.asarray(path.T @ y).ravel()
    return [{"f": None if t.children_left[i] < 0 else str(X.columns[t.feature[i]]),
             "t": None if t.children_left[i] < 0 else round(float(t.threshold[i]), 2),
             "n": int(n[i]), "unsafe": round(float(u[i] / max(n[i], 1)), 3),
             "l": int(t.children_left[i]), "r": int(t.children_right[i])} for i in range(t.node_count)]


def class_balance(y, tests):
    """How the two classes are spread: overall counts, and the unsafe share in each region-test round."""
    return {"unsafe": int(y.sum()), "safe": int(len(y) - y.sum()),
            "rounds": [[int(len(te)), int(y[te].sum()), round(float(y[te].mean()), 3)] for te in tests]}


def calibrate(y, p, tests, bins=10):
    """Turn risk scores into chances with isotonic regression (a step curve that only goes up).
    Honest check: each test fold is mapped by a curve fitted on the other folds only.
    Returns the curve fitted on all scores (for the page), the cross-fitted chances,
    Brier scores (mean squared error of a chance: lower is better) and a table per score group:
    [[mean score, mean chance, share actually unsafe, places]]."""
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import brier_score_loss
    iso = lambda: IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip")
    cal = np.zeros(len(y))
    for te in tests:
        rest = np.setdiff1d(np.arange(len(y)), te)
        cal[te] = iso().fit(p[rest], y[rest]).predict(p[te])
    groups = np.array_split(np.argsort(p), bins)  # equal-size groups from lowest to highest score
    table = [[round(float(p[g].mean()), 3), round(float(cal[g].mean()), 3), round(float(y[g].mean()), 3), int(len(g))]
             for g in groups if len(g)]
    return {"model": iso().fit(p, y), "chance": cal, "table": table,
            "brier_raw": float(brier_score_loss(y, p)), "brier_cal": float(brier_score_loss(y, cal))}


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


PAIRS = [("ROC-AUC", "ROC-AUC"), ("PR-AUC", "PR-AUC"),
         ("Precision @ top 10%", "precision@top10%"), ("Recall @ top 20%", "recall@top20%")]


def export_results(path, df, y, feats, imp, m_rand, sp, args, n_raw):
    """Write everything the HTML report needs to one JSON file.
    sp = spatial results: m (layout 0), mean, sd, aucs, p, f1h, perm, base (see main)."""
    thr, m_sp, p_sp = args.threshold, sp["m"], sp["p"]
    cells, areas, hot = cells_payload(df, args.lat, args.lon, args.target, thr, args.cell_deg, args.min_n)
    ph = ph_comparison(df, args.lat, args.lon, args.target, thr, load_studies(args.studies), args.compare_km)
    pub = sample_published(args.published, df[args.lat].values, df[args.lon].values)
    if pub is not None:
        sites = sample_published(args.published, [st["lat"] for st in ph], [st["lon"] for st in ph])
        for st, v in zip(ph, sites):
            st["published_prob"] = None if np.isnan(v) else round(float(v), 3)
        print(f"Published map read at {int((~np.isnan(pub)).sum()):,} of {len(pub):,} places")
    util = util_by_cc(args.util)
    countries = country_table(df, args.lat, args.lon, args.target, thr, util)
    out = {
        "meta": {"rows": int(len(df)), "rows_raw": int(n_raw), "positive_rate": float(y.mean()),
                 "n_features": len(feats), "threshold": thr, "trees": args.trees,
                 "blocks": args.blocks, "folds": args.folds, "cell_deg": args.cell_deg, "min_n": args.min_n,
                 "spatial_auc": float(sp["mean"]["ROC-AUC"]), "spatial_auc_sd": round(float(sp["sd"]["ROC-AUC"]), 3),
                 "spatial_auc_runs": [round(float(v), 3) for v in sp["aucs"]], "repeats": len(sp["aucs"]),
                 "buffer_km": args.buffer_km,
                 "f1_at_0.5": round(float(m_sp["F1@0.5"]), 3), "best_f1": round(float(m_sp["best F1"]), 3),
                 "best_f1_cutoff": round(float(m_sp["best-F1 cutoff"]), 3),
                 "f1_honest": round(sp["f1h"][0], 3), "f1_honest_cutoff": round(sp["f1h"][1], 3),
                 "brier_raw": round(sp["cal"]["brier_raw"], 4), "brier_cal": round(sp["cal"]["brier_cal"], 4),
                 "brier_base": round(float(y.mean() * (1 - y.mean())), 4),
                 "published": None if pub is None else published_comparison(y, p_sp, sp["cal"]["chance"], pub),
                 "features": list(feats), "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                 **target_summary(df[args.target].values), **run_info(args.csv)},
        "hist": hist_bins(df[args.target].values, thr),
        # [name, random rows, regions (mean over layouts), regions (spread)]
        "metrics": [[n, round(float(m_rand[k]), 3), round(float(sp["mean"][k]), 3), round(float(sp["sd"][k]), 3)]
                    for n, k in PAIRS],
        "importance": [[k, round(float(v), 3)] for k, v in imp.items()],
        "perm_importance": sp["perm"],
        "baselines": sp["base"],
        "budget": budget_table(y, p_sp),
        "calibration": sp["cal"]["table"],
        "cells": cells,
        "errors": errors_payload(df, args.lat, args.lon, y, p_sp, float(m_sp["best-F1 cutoff"]), args.cell_deg),
        # per map square: mean published probability (same order as cells), None where the map has no data
        "published_cells": None if pub is None else [None if np.isnan(v) else round(float(v), 3) for v in
                                                     pd.Series(pub).groupby([_grid(df, args.lat, args.lon, args.cell_deg)[c].values
                                                                             for c in ("gx", "gy")]).mean().values],
        "areas": areas,
        "hotspots": hot,
        "ph": ph,
        "countries": countries,
        "ph_util": util.get("PH"),
        "class_balance": class_balance(y, sp["tests"]),
        "example_tree": sp.get("tree"),
        "whatif": whatif_payload(df, args.lat, args.lon, feats, args.cell_deg, p_sp, sp["cal"]["chance"]),
    }
    with open(path, "w", encoding="utf-8") as f:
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
    a.add_argument("--blocks", type=int, default=100)
    a.add_argument("--folds", type=int, default=5)
    a.add_argument("--trees", type=int, default=100)
    a.add_argument("--repeats", type=int, default=5,
                   help="region layouts for the spatial CV; scores are reported as mean and spread")
    a.add_argument("--buffer-km", type=float, default=0.0,
                   help="drop training rows closer than this to the test regions (0 = off)")
    a.add_argument("--studies", default=str(DATA / "philippine_studies.json"),
                   help="JSON list of local studies to compare with (see philippine_studies.json)")
    a.add_argument("--compare-km", type=float, default=1500.0, help="radius for the local comparison")
    a.add_argument("--published", default=str(DATA / "external" / "eawag" /
                                              "probability_arsenic_gt_10ppb.tif"),
                   help="Eawag's published probability map (GeoTIFF, optional; needs rasterio)")
    a.add_argument("--util", default=str(DATA / "groundwater_utilization_by_country.csv"),
                   help="groundwater-use-by-country CSV (optional)")
    a.add_argument("--min-n", type=int, default=30, help="minimum measurements for an area to appear in the ranked list")
    a.add_argument("--cell-deg", type=float, default=2.0, help="map grid size in degrees (smaller = finer map)")
    a.add_argument("--skip-random", action="store_true", help="skip the naive random CV (saves time)")
    a.add_argument("--out", default=str(ROOT / "outputs" / "ranked_wells.csv"))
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

    # leaf 30 beat leaf 1, 3 and 10 on the region test (Documentations/experiments.md): bigger leaves average out noise
    rf = RandomForestClassifier(n_estimators=args.trees, min_samples_leaf=30, max_features="sqrt",
                                class_weight="balanced_subsample", n_jobs=-1, random_state=0)

    # 1) naive random CV (optimistic because neighbouring wells leak information)
    if not args.skip_random:
        p_rand = cross_val_predict(rf, X, y, cv=StratifiedKFold(args.folds, shuffle=True, random_state=0),
                                   method="predict_proba")[:, 1]
        m_rand = triage_metrics(y, p_rand)
        show("NAIVE random CV (overstated)", m_rand)

    # 2) spatial CV (the honest number), over several region layouts. Layout 0 also gives the ranked
    #    list, the cutoff and permutation importance; the headline scores are the mean over layouts.
    coords = df[[args.lat, args.lon]].values
    runs_m = []
    for s in range(max(1, args.repeats)):
        groups = spatial_blocks(df, args.lat, args.lon, args.blocks, seed=s)
        p, tests, drops = spatial_cv(rf, X, y, groups, args.folds, coords, args.buffer_km, perm=(s == 0))
        runs_m.append(triage_metrics(y, p))
        if s == 0:
            p_sp, tests_sp, drops_sp, groups_sp = p, tests, drops, groups
            show("SPATIAL CV, region layout 0 (use this one)", runs_m[0])
        else:
            print(f"  region layout {s}: ROC-AUC {runs_m[-1]['ROC-AUC']:.3f}")
    m_sp = runs_m[0]
    keys = [k for _, k in PAIRS]
    sp = {"m": m_sp, "p": p_sp, "aucs": [m["ROC-AUC"] for m in runs_m],
          "mean": {k: np.mean([m[k] for m in runs_m]) for k in keys},
          "sd": {k: np.std([m[k] for m in runs_m]) for k in keys},
          "f1h": honest_f1(y, p_sp, tests_sp), "tests": tests_sp}
    print(f"\nSPATIAL CV over {len(runs_m)} layouts: ROC-AUC {sp['mean']['ROC-AUC']:.3f} ± {sp['sd']['ROC-AUC']:.3f}")
    print(f"F1 with a cutoff chosen on the other folds: {sp['f1h'][0]:.3f} (best possible {m_sp['best F1']:.3f})")
    sp["cal"] = calibrate(y, p_sp, tests_sp)
    print(f"Brier score (lower is better): raw scores {sp['cal']['brier_raw']:.4f}, "
          f"calibrated chances {sp['cal']['brier_cal']:.4f}, always guessing the base rate {y.mean() * (1 - y.mean()):.4f}")
    pm = pd.DataFrame(drops_sp, columns=feats)
    sp["perm"] = sorted([[f, round(float(pm[f].mean()), 4), round(float(pm[f].std(ddof=0)), 4)] for f in feats],
                        key=lambda r: -r[1])
    if args.export_json:
        print("\nBaselines on the same region folds:")
        sp["base"] = baselines(X, y, groups_sp, args.folds, m_sp)
        sp["tree"] = example_tree(X, y)

    # final model + importances
    rf.fit(X, y)
    imp = pd.Series(rf.feature_importances_, index=feats).sort_values(ascending=False)
    print("\nFeature importance (impurity-based; treat as a rough guide):")
    print(imp.round(3).to_string())
    if args.model:
        # the calibrator maps a raw score to a chance; it was fitted on region-test scores
        save_model(args.model, {"model": rf, "features": feats, "calibrator": sp["cal"]["model"]})
        print(f"Wrote {args.model} (used by serve.py for what-if predictions)")

    # ranked testing list using out-of-fold spatial predictions
    out = df.assign(risk_score=p_sp, above_threshold=y).sort_values("risk_score", ascending=False)
    out.to_csv(args.out, index=False)
    print(f"\nWrote testing-priority list to {args.out}")
    if args.export_json:
        export_results(args.export_json, df, y, feats, imp, m_rand, sp, args, n_raw)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        ax = imp.iloc[::-1].plot.barh(figsize=(6, 3 + 0.25 * len(imp)))
        ax.set_xlabel("importance")
        plt.tight_layout()
        png = pathlib.Path(args.out).with_name("feature_importance.png")  # next to the ranked CSV
        plt.savefig(png, dpi=150)
        print(f"Wrote {png}")
    except Exception as e:  # plotting is optional
        print("Skipped plot:", e)


if __name__ == "__main__":
    main()
