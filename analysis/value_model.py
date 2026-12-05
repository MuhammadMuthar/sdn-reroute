#!/usr/bin/env python3
"""Chunk 9: fit and evaluate the net-value estimators (LOG.md 2026-12-05).

10-fold CV grouped by state: MAE (Mbit/s) per estimator, and for each decision
rule the mean realised V and retransmission change of the action it would pick
among {stay (0, 0), q1, q2} of a held-out state. Final fits on all rows:
<models>/value_gbr.joblib, <models>/value_formula.json.

  .venv/bin/python analysis/value_model.py --data F.csv [--data G.csv] \\
      --out results/model/<n> --models models/chunk9
"""

import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from analysis.gate import mean_ci  # noqa: E402
from controllers import valuecost, valuefeat  # noqa: E402

ESTIMATORS = ["mean", "formula", "gbr"]
THETAS = (0.0, 5.0, 10.0)


def make_gbr():
    from sklearn.ensemble import GradientBoostingRegressor
    return GradientBoostingRegressor(n_estimators=300, max_depth=3, learning_rate=0.03,
                                     subsample=0.8, min_samples_leaf=5, random_state=0)


def X(df):
    return np.array([valuefeat.vector(r) for r in df.to_dict("records")])


def fit_formula(df):
    a = np.array([[valuecost.FormulaValue.terms(r)[k] for k in valuecost.FormulaValue.TERMS]
                  for r in df.to_dict("records")])
    coef, *_ = np.linalg.lstsq(a, df.V.to_numpy(float) / valuecost.LINK_MBPS, rcond=None)
    return valuecost.FormulaValue(coef=dict(zip(valuecost.FormulaValue.TERMS, map(float, coef))))


def fit_predict(name, tr, te):
    if name == "mean":
        return np.full(len(te), tr.V.mean())
    if name == "formula":
        return np.array(fit_formula(tr).predict_many(te.to_dict("records")))
    return make_gbr().fit(X(tr), tr.V.to_numpy(float)).predict(X(te))


def crossval(df):
    from sklearn.model_selection import GroupKFold
    pred = {n: np.full(len(df), np.nan) for n in ESTIMATORS}
    folds = []
    for k, (tr, te) in enumerate(GroupKFold(10).split(df, groups=df.group)):
        for n in ESTIMATORS:
            p = fit_predict(n, df.iloc[tr], df.iloc[te])
            pred[n][te] = p
            folds.append(dict(fold=k, estimator=n,
                              mae=float(np.mean(np.abs(p - df.V.iloc[te].to_numpy())))))
    return pd.DataFrame(folds), pred


def choose(g, rule, theta, pred):
    """Row index the rule moves to among a state's rows, or None (stay)."""
    if rule in ("greedy", "cooldown"):
        i = g.U_q.idxmin()
        return i if g.gain[i] > (0.0 if rule == "greedy" else 0.1) else None
    s = g.V if rule == "oracle" else pd.Series(pred[rule], index=pred["index"]).loc[g.index]
    i = s.idxmax()
    return i if s[i] > theta else None


def policies(df, pred):
    pred = dict(pred, index=df.index)
    rules = [("stay", None), ("greedy", None), ("cooldown", None)] + \
        [(r, t) for r in ("formula", "gbr") for t in THETAS] + [("oracle", 0.0)]
    rows = []
    for rule, theta in rules:
        recs = []
        for _, g in df.groupby("group"):
            i = None if rule == "stay" else choose(g, rule, theta or 0.0, pred)
            recs.append((0.0, 0.0, 0) if i is None else (g.V[i], g.dRetr[i], 1))
        a = np.array(recs, float)
        for q in sorted(df.queue.unique()):
            pass
        m, h = mean_ci(a[:, 0])
        mr, hr = mean_ci(a[:, 1])
        rows.append(dict(rule=rule, theta="" if theta is None else theta, states=len(a),
                         V=m, V_ci95=h, dRetr=mr, dRetr_ci95=hr, moved=a[:, 2].mean()))
    return pd.DataFrame(rows)


def md(df, f="%.3g"):
    L = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        L.append("| " + " | ".join(f % v if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(L)


def main():
    import joblib
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--models", required=True)
    a = ap.parse_args()
    df = pd.concat([pd.read_csv(p) for p in a.data], ignore_index=True)
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.models, exist_ok=True)
    folds, pred = crossval(df)
    summ = []
    for n in ESTIMATORS:
        m, h = mean_ci(folds[folds.estimator == n].mae)
        row = dict(estimator=n, mae=m, mae_ci95=h,
                   sign_agreement=float(np.mean((pred[n] > 0) == (df.V > 0))))
        for q in sorted(df.queue.unique()):
            s = (df.queue == q).to_numpy()
            row["mae_queue%d" % q] = float(np.mean(np.abs(pred[n][s] - df.V[s])))
        summ.append(row)
    summ = pd.DataFrame(summ)
    pol = policies(df, pred)
    sha = {p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] for p in a.data}
    text = ["# Chunk 9: net value of a move", "",
            "%d rows, %d states. Data: %s. V in Mbit/s over 10 s. 10-fold CV grouped by state."
            % (len(df), df.group.nunique(), ", ".join("%s (%s)" % kv for kv in sha.items())), "",
            md(summ), "", "## Realised value of each rule's choice among {stay, q1, q2}, "
            "held-out predictions, mean over states", "", md(pol), ""]
    open(os.path.join(a.out, "value_summary.md"), "w").write("\n".join(text))
    summ.to_csv(os.path.join(a.out, "value_mae.csv"), index=False)
    pol.to_csv(os.path.join(a.out, "value_policies.csv"), index=False)
    folds.to_csv(os.path.join(a.out, "value_folds.csv"), index=False)
    pd.DataFrame(dict(group=df.group, arm=df.arm, V=df.V, **pred)).to_csv(
        os.path.join(a.out, "value_predictions.csv"), index=False)
    joblib.dump(dict(model=make_gbr().fit(X(df), df.V.to_numpy(float)),
                     features=valuefeat.FEATURES, n_rows=len(df), data_sha256=sha),
                os.path.join(a.models, "value_gbr.joblib"))
    f = fit_formula(df)
    json.dump(dict(coef=f.coef, n_rows=len(df), data_sha256=sha),
              open(os.path.join(a.models, "value_formula.json"), "w"), indent=1)
    print("\n".join(text))


if __name__ == "__main__":
    main()
