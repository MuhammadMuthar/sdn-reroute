#!/usr/bin/env python3
"""Chunk 9 (LOG.md 2026-12-05): training states for the net value of a move.

One state = one seeded draw of the traffic (K ~ U{2..7} elephants, the moved
flow E1 on spine p with n_p others, the rest on the other spines, 30/60 Mbit/s
caps with probability 0.1 each, mice on or off, t_move ~ U[8, 16] s). Three runs
with that seed under the monitor-only controller, everything pinned: S (sham
flow-mod to p at t_move) and M<q> for two random q != p. States are written in
blocks so a campaign can stop at a block boundary.

  python3 experiments/value_design.py --states 180 --seed 99 --block 20 --out DIR
writes DIR/jobs-b<nn>.json (runner.py replay --spec) and DIR/design.csv.
"""

import argparse
import copy
import csv
import json
import math
import os
import random
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from experiments.traffic import make_schedule, resolve  # noqa: E402

SPINES = (1, 2, 3, 4)
DELAYS = [1.0, 1.0, 20.0, 50.0]
SYSCTL = {"net.ipv4.tcp_congestion_control": "cubic", "net.ipv4.tcp_recovery": "1"}
CAP_P = 0.1                  # each of 30M, 60M


def draw(rng, k, seed):
    K = rng.randint(2, 7)
    p = rng.choice(SPINES)
    n_p = min(rng.choices([1, 2, 3], weights=[0.5, 0.35, 0.15])[0], K - 1)
    others = sorted(rng.sample(["E%d" % i for i in range(2, 9)], K - 1),
                    key=lambda e: int(e[1:]))
    rng.shuffle(others)
    place = {e: (p if i < n_p else rng.choice([s for s in SPINES if s != p]))
             for i, e in enumerate(others)}
    place["E1"] = p
    caps = {}
    for e in sorted(place):
        u = rng.random()
        if u < 2 * CAP_P:
            caps[e] = "30M" if u < CAP_P else "60M"
    return dict(state=k, seed=seed, K=K, p=p, n_p=n_p, place=place, caps=caps,
                mice=rng.random() < 0.5, t_move=round(rng.uniform(8.0, 16.0), 3),
                qs=sorted(rng.sample([s for s in SPINES if s != p], 2)))


def schedule(st, arm):
    sc = resolve("value_moves")
    sc["duration"] = int(math.ceil(st["t_move"] + 11.0))
    sc["mice"]["t_end"] = sc["duration"] - 2.0
    s = make_schedule(sc, st["seed"])
    s["elephants"] = [e for e in s["elephants"] if e["id"] in st["place"]]
    if not st["mice"]:
        s["mice"] = []
    for e in s["elephants"]:
        if e["id"] in st["caps"]:
            e["pacing"] = st["caps"][e["id"]]
    s["condition"] = arm
    s["sysctl"] = dict(SYSCTL)
    s["spine_delay_ms"] = list(DELAYS)
    s["pins"] = [dict(flow=f, spine=st["place"][f]) for f in sorted(st["place"])]
    q = st["p"] if arm == "S" else int(arm[1:])
    s["moves"] = [dict(at=st["t_move"], flow="E1", spine=q)]
    s["tagged"], s["snapshots"], s["ack_spine"] = [], [], None
    s["design"] = dict(kind="value", state=st["state"], arm=arm, p=st["p"], q=q,
                       t_move=st["t_move"], place=st["place"], caps=st["caps"])
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--states", type=int, default=180)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--block", type=int, default=20)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    states = [draw(rng, k, 100000 + a.seed * 1000 + k) for k in range(a.states)]
    os.makedirs(a.out, exist_ok=True)
    for b in range(0, a.states, a.block):
        jobs = []
        for st in states[b:b + a.block]:
            arms = ["S"] + ["M%d" % q for q in st["qs"]]
            rng.shuffle(arms)
            for arm in arms:
                jobs.append(dict(run_id="s%03d-%s" % (st["state"], arm), controller="ecmp_mon",
                                 condition=arm, rep=st["state"], schedule=schedule(st, arm)))
        json.dump(dict(source="value_design", design_seed=a.seed, jobs=jobs),
                  open(os.path.join(a.out, "jobs-b%02d.json" % (b // a.block)), "w"))
    with open(os.path.join(a.out, "design.csv"), "w", newline="") as f:
        w = csv.writer(f)
        cols = ["state", "seed", "K", "p", "n_p", "qs", "mice", "t_move", "place", "caps"]
        w.writerow(cols)
        for st in states:
            w.writerow([json.dumps(st[c], sort_keys=True) if isinstance(st[c], (dict, list))
                        else st[c] for c in cols])
    print("%d states, %d runs -> %s" % (a.states, 3 * a.states, a.out))


if __name__ == "__main__":
    main()
