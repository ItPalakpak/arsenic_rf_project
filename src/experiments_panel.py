#!/usr/bin/env python3
"""
Experiments for the panel's questions (December 2026): single decision tree vs forest,
class imbalance handling, and ways to raise accuracy. Every row uses the same region
layouts (region test, 5 rounds), so rows are comparable with each other and with
Documentations/experiments.md. Nothing here changes the model the page uses.

  python src/experiments_panel.py                       # all groups, 3 layouts (about 45 min)
  python src/experiments_panel.py --only tree --layouts 1
Writes Documentations/experiments_panel.md
"""
import argparse
import pathlib
import time

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.tree import DecisionTreeClassifier

import well_risk_rf as w

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = ("pet precip aridity temp aet alpha_Priestley_Taylor twi "
        "clay_topsoil pH_subsoil sand_subsoil fluvisols").split()
NOT_FEATURES = ("Latitude", "Longitude", "As_ppb")


def forest(trees=100, **kw):
    s = dict(n_estimators=trees, min_samples_leaf=30, max_features="sqrt",
             class_weight="balanced_subsample", n_jobs=-1, random_state=0)
    s.update(kw)
    return RandomForestClassifier(**s)


def tree(**kw):
    s = dict(class_weight="balanced", random_state=0)
    s.update(kw)
    return DecisionTreeClassifier(**s)


class Resampled(BaseEstimator, ClassifierMixin):
    """Fit `model` on a resampled training set: 'under' drops safe rows, 'over' repeats unsafe rows,
    until both classes are the same size. Only the training rows are resampled; test rows never are."""
    def __init__(self, model=None, how="under", seed=0):
        self.model, self.how, self.seed = model, how, seed

    def fit(self, X, y):
        rng = np.random.default_rng(self.seed)
        pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
        if self.how == "under":
            idx = np.concatenate([pos, rng.choice(neg, len(pos), replace=False)])
        else:
            idx = np.concatenate([neg, pos, rng.choice(pos, len(neg) - len(pos), replace=True)])
        self.m_ = clone(self.model).fit(X.iloc[idx], y[idx])
        self.classes_ = self.m_.classes_
        return self

    def predict_proba(self, X):
        return self.m_.predict_proba(X)


def oof(model, X, y, groups, stratified):
    """Out-of-fold scores on the region test; stratified=True keeps the unsafe share similar in every round."""
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=0) if stratified else GroupKFold(5)
    p, tests, shares = np.zeros(len(y)), [], []
    for tr, te in cv.split(X, y, groups):
        p[te] = clone(model).fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[te])[:, 1]
        tests.append(te); shares.append(y[te].mean())
    return p, tests, shares


def score(df, y, feats, layouts, model, stratified=False):
    keys = ("ROC-AUC", "PR-AUC", "P@10", "F1 honest", "Acc@0.5", "BalAcc honest", "fold spread")
    rows = []
    for s in range(layouts):
        g = w.spatial_blocks(df, "Latitude", "Longitude", 100, seed=s)
        p, tests, shares = oof(model, df[feats], y, g, stratified)
        m = w.triage_metrics(y, p)
        f1h, _ = w.honest_f1(y, p, tests)
        # balanced accuracy with the honest (other-fold) F1 cutoff
        pred = np.zeros(len(y), dtype=int)
        for te in tests:
            rest = np.setdiff1d(np.arange(len(y)), te)
            pred[te] = p[te] >= w.best_cutoff(y[rest], p[rest])[1]
        rows.append([m["ROC-AUC"], m["PR-AUC"], m["precision@top10%"], f1h,
                     accuracy_score(y, p >= 0.5), balanced_accuracy_score(y, pred), np.ptp(shares)])
    r = np.array(rows)
    return dict(zip(keys, zip(r.mean(0), r.std(0))))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--csv", default=str(ROOT / "data" / "arsenic_concentrations_predictor_data.csv"))
    a.add_argument("--layouts", type=int, default=3)
    a.add_argument("--only", choices=["tree", "imbalance", "accuracy"])
    a.add_argument("--out", default=str(ROOT / "Documentations" / "experiments_panel.md"))
    args = a.parse_args()

    raw = pd.read_csv(args.csv, on_bad_lines="skip").replace(-9999, np.nan)
    every = [c for c in raw.columns if c not in NOT_FEATURES]
    groups = {
        "tree": [("forest, leaf 30 (current)", BASE, forest(), False)]
                + [(f"single tree, depth {d or 'any'}, leaf {l}", BASE, tree(max_depth=d, min_samples_leaf=l), False)
                   for d, l in ((3, 1), (5, 1), (8, 30), (12, 100), (None, 3), (None, 300))],
        "imbalance": [("forest, balanced_subsample weights (current)", BASE, forest(), False),
                      ("forest, no class weights", BASE, forest(class_weight=None), False),
                      ("forest, balanced weights", BASE, forest(class_weight="balanced"), False),
                      ("forest, undersample safe rows", BASE, Resampled(forest(class_weight=None), "under"), False),
                      ("forest, oversample unsafe rows", BASE, Resampled(forest(class_weight=None), "over"), False),
                      ("forest, current + stratified region rounds", BASE, forest(), True)],
        "accuracy": [("forest, 100 trees (current)", BASE, forest(), False),
                     ("forest, 300 trees", BASE, forest(trees=300), False),
                     ("forest, leaf 50", BASE, forest(min_samples_leaf=50), False),
                     (f"forest, all {len(every)} clues", every, forest(), False),
                     (f"forest, all {len(every)} clues, 300 trees", every, forest(trees=300), False)],
    }
    head = ("| Variant | ROC-AUC | PR-AUC | Hit rate, riskiest 10% | F1 (fair cutoff) | "
            "Balanced accuracy (fair cutoff) | Accuracy at 0.5 | Unsafe-share range across rounds |")
    lines = ["# Panel experiments on the region test\n",
             f"Run {time.strftime('%Y-%m-%d %H:%M')}. 100 regions, 5 rounds, {args.layouts} region layouts. "
             "Mean ± spread over layouts. Fair cutoff = the best-F1 cutoff picked on the other 4 rounds. "
             "Generated by `src/experiments_panel.py`.\n"]
    for name, rows in groups.items():
        if args.only and name != args.only:
            continue
        lines += [f"\n## {name.capitalize()}\n", head, "|---|---|---|---|---|---|---|---|"]
        for label, feats, model, strat in rows:
            df = raw.dropna(subset=["Latitude", "Longitude", "As_ppb"] + feats).reset_index(drop=True)
            y = (df["As_ppb"] > 10).astype(int).values
            t = time.time()
            r = score(df, y, feats, args.layouts, model, strat)
            cell = lambda k, pct=False: (f"{r[k][0]:.1%} ± {r[k][1]:.1%}" if pct else f"{r[k][0]:.3f} ± {r[k][1]:.3f}")
            lines.append(f"| {label} | {cell('ROC-AUC')} | {cell('PR-AUC')} | {cell('P@10')} | {cell('F1 honest')} | "
                         f"{cell('BalAcc honest')} | {cell('Acc@0.5', True)} | {cell('fold spread', True)} |")
            print(f"{name:<9} {label:<46} " + "  ".join(f"{k} {v[0]:.3f}" for k, v in r.items())
                  + f"  ({time.time() - t:.0f}s)", flush=True)
            pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
