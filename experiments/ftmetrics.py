#!/usr/bin/env python3
"""Per-run metrics for the fat-tree training-round runs (Chunk 8).

  ftmetrics.py run <run_dir>      -> rounds.csv, run_summary.json
  ftmetrics.py collect <campaign> -> runs.csv (one row per run)

Round completion time (pre-registered, LOG.md 2026-11-30) = max over the
ring flows of the receiver's t_last for that round - the coordinator's
t_start. A round counts if all ring flows completed it and it started in
[warmup, duration - 5] s after t0. Per run: mean, median, p99 (nearest rank)
and max of those rounds.
"""

import csv
import glob
import gzip
import json
import math
import os
import sys


def opn(path):
    if os.path.exists(path):
        return open(path)
    if os.path.exists(path + ".gz"):
        return gzip.open(path + ".gz", "rt")
    return None


def nearest_rank(xs, q):
    xs = sorted(xs)
    if not xs:
        return math.nan
    return xs[max(0, math.ceil(q * len(xs)) - 1)]


def run_metrics(rd):
    meta = json.load(open(os.path.join(rd, "meta.json")))
    sched = json.load(open(os.path.join(rd, "schedule.json")))
    t0, D = meta["t0"], sched["duration"]
    starts = {}
    with open(os.path.join(rd, "coord_rounds.csv")) as f:
        for r in csv.DictReader(f):
            starts[int(r["round"])] = float(r["t_start"])
    fin = {}                     # round -> {flow: t_last}
    for e in sched["ring"]:
        f = opn(os.path.join(rd, "ring_%s.csv" % e["id"]))
        if f is None:
            continue
        for r in csv.DictReader(f):
            fin.setdefault(int(r["round"]), {})[e["id"]] = float(r["t_last"])
    rows = []
    n_ring = len(sched["ring"])
    for rnd in sorted(starts):
        ts = starts[rnd]
        got = fin.get(rnd, {})
        complete = len(got) == n_ring
        t_end = max(got.values()) if complete else math.nan
        slow = max(got, key=got.get) if complete else ""
        rows.append(dict(round=rnd, t_start=ts - t0, t_end=(t_end - t0) if complete else math.nan,
                         rt=(t_end - ts) if complete else math.nan, complete=int(complete),
                         slowest=slow,
                         in_window=int(complete and sched["warmup"] <= ts - t0 <= D - 5)))
    with open(os.path.join(rd, "rounds.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["round"])
        w.writeheader()
        w.writerows(rows)
    rts = [r["rt"] for r in rows if r["in_window"]]
    s = dict(run_id=meta["run_id"], controller=meta["controller"], scenario=sched["scenario"],
             condition=sched.get("condition", ""), seed=sched["seed"],
             schedule_sha256=sched.get("sha256"), boot_id=meta.get("boot_id"),
             errors=len(meta.get("errors", [])), n_rounds=len(rows),
             n_rounds_complete=sum(r["complete"] for r in rows), n_rounds_window=len(rts),
             round_mean=sum(rts) / len(rts) if rts else math.nan,
             round_p50=nearest_rank(rts, 0.5), round_p99=nearest_rank(rts, 0.99),
             round_max=max(rts) if rts else math.nan)
    # controller moves
    evs = [e for e in (meta.get("controller_events") or []) if e.get("origin") == "policy"
           and e.get("ok")]
    last = {}
    flaps = slow = 0
    for e in evs:
        k = json.dumps(e["flow"], sort_keys=True)
        if k in last and last[k][0] == e["spine"]:
            flaps += 1               # back onto the path it left in its previous move
        last[k] = (e.get("from_spine"), e["spine"])
        slow += e["spine"] in (3, 4)
    s.update(n_moves=len(evs), n_flaps=flaps, moves_to_slow=slow,
             moves_per_min=len(evs) / (D / 60.0))
    held = 0
    pl = opn(os.path.join(rd, "policy_log.jsonl"))
    if pl is not None:
        for line in pl:
            r = json.loads(line)
            if r.get("kind") == "held":
                held += len(r.get("held", []))
    s["held_moves"] = held
    # background elephants
    gp = []
    for e in sched["elephants"]:
        f = opn(os.path.join(rd, "iperf_server_%s.json" % e["id"]))
        try:
            j = json.load(f)
            gp.append(j["end"]["sum_received"]["bits_per_second"] / 1e6)
        except Exception:
            gp.append(math.nan)
    s["bg_goodput_mean"] = sum(gp) / len(gp) if gp else math.nan
    c = json.load(open(os.path.join(rd, "counters.json")))
    if "start" in c and "end" in c:
        s["retrans"] = sum(c["end"][h].get("TcpRetransSegs", 0) - c["start"][h].get("TcpRetransSegs", 0)
                           for h in c["end"] if h != "t")
    json.dump(s, open(os.path.join(rd, "run_summary.json"), "w"), indent=1)
    return s


def collect(camp):
    rows = []
    for p in sorted(glob.glob(os.path.join(camp, "runs", "*", "run_summary.json"))):
        rows.append(json.load(open(p)))
    if not rows:
        return
    keys = list(rows[0])
    with open(os.path.join(camp, "runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("%s: %d runs -> runs.csv" % (camp, len(rows)))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        print(json.dumps(run_metrics(sys.argv[2]), indent=1))
    else:
        collect(sys.argv[2])
