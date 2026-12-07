#!/usr/bin/env python3
"""Chunk 8: held-out-topology test of the damage models (proposal: prediction
error on held-out topologies; pre-registration LOG.md 2026-11-30).

Target dest_total_deficit_W10 (bytes over 10 s; the only label both datasets
have). Train every estimator of analysis/damage_model.py (mean, formula,
tree, gbr; same fixed hyperparameters, inputs controllers/cost.FEATURES) on
one topology's dataset and test on the other's, both ways. Reported: MAE on
the test topology, its 95 % bootstrap CI over test rows, and for context the
MAE of the test topology's own mean (an in-topology oracle, not a model).

  .venv/bin/python analysis/ft_topology_split.py --ls <leaf-spine dataset.csv> \\
      --ft <fat-tree dataset.csv> --out results/model/<n>/topology_split
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from analysis import damage_model as dm  # noqa: E402

TARGET = "dest_total_deficit_W10"


def boot_ci(err, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    m = [np.mean(rng.choice(err, len(err))) for _ in range(n)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ls", required=True)
    ap.add_argument("--ft", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    data = {}
    for name, path in (("leafspine", a.ls), ("fattree", a.ft)):
        d = pd.read_csv(path)
        d = d[(d.replay_ok == 1) & d[TARGET].notna()].reset_index(drop=True)
        data[name] = d
    rows = []
    for tr, te in (("leafspine", "fattree"), ("fattree", "leafspine")):
        dtr, dte = data[tr], data[te]
        ytr, yte = dtr[TARGET].to_numpy(float), dte[TARGET].to_numpy(float)
        for name in dm.ESTIMATORS:
            p = dm.predict(name, dm.fit(name, dtr, ytr), dte)
            err = np.abs(p - yte)
            lo, hi = boot_ci(err)
            rows.append(dict(train=tr, test=te, estimator=name, n_train=len(dtr), n_test=len(dte),
                             mae=float(err.mean()), mae_lo=lo, mae_hi=hi))
        err = np.abs(yte - yte.mean())
        lo, hi = boot_ci(err)
        rows.append(dict(train="(test's own mean)", test=te, estimator="oracle mean",
                         n_train=len(dte), n_test=len(dte), mae=float(err.mean()),
                         mae_lo=lo, mae_hi=hi))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(a.out, "topology_split.csv"), index=False)
    with open(os.path.join(a.out, "topology_split.md"), "w") as f:
        f.write("# Held-out topology test (Chunk 8)\n\nTarget %s. MAE in kB on the test "
                "topology, [95 %% bootstrap CI over test rows].\n\n| train | test | estimator | "
                "n train | n test | MAE kB |\n|---|---|---|---|---|---|\n" % TARGET)
        for r in rows:
            f.write("| %s | %s | %s | %d | %d | %.0f [%.0f, %.0f] |\n" % (
                r["train"], r["test"], r["estimator"], r["n_train"], r["n_test"],
                r["mae"] / 1e3, r["mae_lo"] / 1e3, r["mae_hi"] / 1e3))
    print(open(os.path.join(a.out, "topology_split.md")).read())


if __name__ == "__main__":
    main()
