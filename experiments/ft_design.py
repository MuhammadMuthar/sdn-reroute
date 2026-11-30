#!/usr/bin/env python3
"""Matched move / no-move trials on the fat-tree (Chunk 8 damage dataset;
pre-registration LOG.md 2026-11-30).

Trial i: the ring8 schedule with seed design_seed*1000 + i, every ring and
background flow pinned to a seeded path (core 1-4) from the start; at t_move ~
U[t_lo, t_hi] s one seeded ring flow E is moved from its path p to a seeded
q != p (run "<i>-move") or not (run "<i>-stay"). In both runs the runner asks
the controller (monitor only, ecmp_mon) for E's feature record for p -> q at
t_move, so the dataset's features come from the controller's own code.

  python3 experiments/ft_design.py --trials 40 --seed 88 --out results/ftdata/<n>/jobs.json
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments.fttraffic import make_schedule  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=40)
    ap.add_argument("--seed", type=int, default=88)
    ap.add_argument("--t-move", default="15,25")
    ap.add_argument("--controller", default="ecmp_mon")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lo, hi = (float(x) for x in a.t_move.split(","))
    rng = random.Random(a.seed)
    jobs = []
    for i in range(1, a.trials + 1):
        base = make_schedule("ring8", a.seed * 1000 + i)
        pins = {e["id"]: rng.randint(1, 4) for e in base["ring"] + base["elephants"]}
        e = rng.choice(base["ring"])
        p = pins[e["id"]]
        q = rng.choice([k for k in range(1, 5) if k != p])
        t_move = round(rng.uniform(lo, hi), 3)
        for arm in ("move", "stay"):
            s = json.loads(json.dumps(base))
            s["scenario"], s["condition"] = "ftdamage", arm
            s["pins"] = [dict(flow=fid, spine=k) for fid, k in sorted(pins.items())]
            s["probes"] = [dict(at=t_move, flow=e["id"], from_spine=p, to=q,
                                move=arm == "move")]
            s["trial"] = i
            jobs.append(dict(run_id="t%02d-%s" % (i, arm), controller=a.controller,
                             condition=arm, rep=i, schedule=s))
    # matched arms back to back, arm order randomised per trial
    out = []
    for i in range(0, len(jobs), 2):
        pair = jobs[i:i + 2]
        rng.shuffle(pair)
        out += pair
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(dict(source=dict(design="ft_design.py", trials=a.trials, seed=a.seed,
                               t_move=[lo, hi]), jobs=out), open(a.out, "w"), indent=1)
    print("%d jobs -> %s" % (len(out), a.out))


if __name__ == "__main__":
    main()
