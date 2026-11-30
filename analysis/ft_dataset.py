#!/usr/bin/env python3
"""Chunk 8: labels and features of the fat-tree damage dataset (matched move /
stay trials from experiments/ft_design.py; pre-registration LOG.md 2026-11-30).

Per trial (one row):
  features   the controller's own pre-move record for E, p -> q, from the MOVE
             run's probe (controllers/hedera.py "features" command), i.e. what
             the controller would have seen when deciding this move
  Delta_s    training-time delay of the move. In each arm, r0 = the round in
             progress at that arm's probe time t_m; K = the number of rounds
             the STAY arm completes in (t_m, t_m + 10 s] (at least 1); span =
             T_end(r0 + K - 1) - T_end(r0 - 1) (the time to do those K rounds
             from the same round boundary). Delta_s = span_move - span_stay;
             negative = the move sped training up.
  cost_round_bytes   C = gain_bytes + Delta_s x link bytes/s (12.5e6 at 100
             Mbit/s): the unchanged rule "move if gain_bytes > C_hat" is then
             "move if the predicted Delta < 0" (gain_bytes as controllers/cost)
  dest_total_deficit_W10   bytes delivered over [t_m, t_m + 10] by E and every
             flow whose pinned path shares a shaped link with E's path q,
             stay minus move (the leaf-spine chunks' damage number, for the
             cross-topology test); moved_deficit_W10 (E alone) and
             bystander_deficit_W10 (the rest) are its two parts
A trial is usable (replay_ok = 1) if both runs have no errors, the move
succeeded, both probes returned a feature record and r0 - 1 >= 1.

  .venv/bin/python analysis/ft_dataset.py --design results/ftdata/<n> --out results/ftdata/<n>/dataset
"""

import argparse
import csv
import gzip
import json
import math
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from controllers import cost  # noqa: E402
from topologies.ftlayout import layout, path_links  # noqa: E402

W = 10.0
LAY = layout()


def opn(p):
    if os.path.exists(p):
        return open(p)
    if os.path.exists(p + ".gz"):
        return gzip.open(p + ".gz", "rt")
    return None


def round_table(rd, t0):
    """round -> (t_start, t_end) relative to t0 (t_end NaN if incomplete)."""
    st = {int(r["round"]): float(r["t_start"]) - t0
          for r in csv.DictReader(open(os.path.join(rd, "coord_rounds.csv")))}
    sched = json.load(open(os.path.join(rd, "schedule.json")))
    fin = {}
    for e in sched["ring"]:
        f = opn(os.path.join(rd, "ring_%s.csv" % e["id"]))
        for r in csv.DictReader(f):
            fin.setdefault(int(r["round"]), []).append(float(r["t_last"]) - t0)
    n = len(sched["ring"])
    return {k: (v, max(fin[k]) if len(fin.get(k, [])) == n else math.nan) for k, v in st.items()}


def r_in_progress(rt, t):
    ks = [k for k, (s, _) in rt.items() if s <= t]
    return max(ks) if ks else None


def bytes_between(rd, fid, sched, a, b, t0):
    """Bytes delivered to flow fid's receiver in [a, b] s after t0."""
    if fid.startswith("R"):
        f = opn(os.path.join(rd, "ring_%s_bytes.csv" % fid))
        ts, bs = [], []
        for r in csv.DictReader(f):
            ts.append(float(r["t"]) - t0)
            bs.append(float(r["bytes"]))
        ts, bs = np.array(ts), np.array(bs)
        if len(ts) == 0:
            return math.nan
        return float(np.interp(b, ts, bs, left=0) - np.interp(a, ts, bs, left=0))
    j = json.load(opn(os.path.join(rd, "iperf_server_%s.json" % fid)))
    meta = json.load(open(os.path.join(rd, "meta.json")))
    ts0 = meta["elephant_start"][fid] - t0
    tot = 0.0
    for it in j.get("intervals", []):
        s = it["sum"]
        lo, hi = ts0 + s["start"], ts0 + s["end"]
        ov = max(0.0, min(hi, b) - max(lo, a))
        if hi > lo:
            tot += s["bytes"] * ov / (hi - lo)
    return tot


def arm(rd):
    meta = json.load(open(os.path.join(rd, "meta.json")))
    sched = json.load(open(os.path.join(rd, "schedule.json")))
    t0 = meta["t0"]
    pr = (meta.get("probes") or [None])[0]
    return meta, sched, t0, pr


def trial_row(rd_move, rd_stay):
    mm, sm, t0m, pm = arm(rd_move)
    ms, ss, t0s, ps = arm(rd_stay)
    row = dict(trial=sm.get("trial"), group=sm.get("trial"), replay_ok=0)
    ok = (not mm["errors"] and not ms["errors"] and pm and ps and pm.get("reply", {}).get("ok")
          and pm["features"].get("ok") and ps["features"].get("ok"))
    if not ok:
        row["why"] = "errors/probe"
        return row
    feat = pm["features"]
    for k in cost.CONTROLLER_FEATURES:
        row[k] = feat.get(k)
    row.update(cost.derive(feat))
    row.update(flow=pm["flow"], from_spine=pm["from_spine"], to_spine=pm["to"],
               is_elephant=feat.get("is_elephant"), t_move=pm["t"] - t0m,
               stay_rate_mbps=ps["features"].get("rate_mbps"))
    tm, ts_ = pm["t"] - t0m, ps["t"] - t0s
    rtm, rts = round_table(rd_move, t0m), round_table(rd_stay, t0s)
    r0m, r0s = r_in_progress(rtm, tm), r_in_progress(rts, ts_)
    if r0m is None or r0s is None or r0m < 2 or r0s < 2:
        row["why"] = "no round before the move"
        return row
    K = sum(1 for k, (s, e) in rts.items() if k >= r0s and ts_ < e <= ts_ + W)
    K = max(K, 1)
    try:
        span_m = rtm[r0m + K - 1][1] - rtm[r0m - 1][1]
        span_s = rts[r0s + K - 1][1] - rts[r0s - 1][1]
    except KeyError:
        row["why"] = "rounds missing after the move"
        return row
    if not (np.isfinite(span_m) and np.isfinite(span_s)):
        row["why"] = "incomplete round"
        return row
    delta = span_m - span_s
    link = cost.link_of(feat)
    g = min(max(float(feat["gain_mbps"]), 0.0), max(link - float(feat["rate_mbps"]), 0.0))
    gain_b = cost.mbps_to_bytes(g)
    row.update(r0_move=r0m, r0_stay=r0s, K=K, span_move_s=span_m, span_stay_s=span_s,
               delta_s=delta, gain_bytes=gain_b,
               cost_round_bytes=gain_b + delta * link * 1e6 / 8.0)
    # destination-path deficit (leaf-spine label) over [t_m, t_m + W]
    flows = {e["id"]: e for e in sm["ring"] + sm["elephants"]}
    pins = {p["flow"]: p["spine"] for p in sm["pins"]}
    E = flows[pm["flow"]]
    q_links = set(path_links(LAY, E["src_edge"], E["dst_edge"], pm["to"]))
    by = [fid for fid, e in flows.items() if fid != E["id"] and
          q_links & set(path_links(LAY, e["src_edge"], e["dst_edge"], pins[fid]))]
    mv = (bytes_between(rd_stay, E["id"], ss, ts_, ts_ + W, t0s) -
          bytes_between(rd_move, E["id"], sm, tm, tm + W, t0m))
    bys = sum(bytes_between(rd_stay, f, ss, ts_, ts_ + W, t0s) -
              bytes_between(rd_move, f, sm, tm, tm + W, t0m) for f in by)
    row.update(moved_deficit_W10=mv, bystander_deficit_W10=bys,
               dest_total_deficit_W10=mv + bys, n_bystanders=len(by),
               bystanders=",".join(by), replay_ok=1, why="")
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    runs = os.path.join(a.design, "runs")
    trials = sorted({d.split("-")[0] for d in os.listdir(runs)})
    rows = []
    for t in trials:
        m, s = os.path.join(runs, t + "-move"), os.path.join(runs, t + "-stay")
        if not (os.path.exists(os.path.join(m, "meta.json")) and
                os.path.exists(os.path.join(s, "meta.json"))):
            rows.append(dict(trial=int(t[1:]), replay_ok=0, why="run missing"))
            continue
        rows.append(trial_row(m, s))
    df = pd.DataFrame(rows)
    df["topology"] = "fattree"
    df.to_csv(os.path.join(a.out, "dataset.csv"), index=False)
    ok = df[df.replay_ok == 1]
    with open(os.path.join(a.out, "summary.md"), "w") as f:
        f.write("# Fat-tree damage dataset (Chunk 8)\n\n%d trials, %d usable.\n\n" % (len(df), len(ok)))
        if len(ok):
            from analysis.gate import mean_ci
            for col, unit, sc in (("delta_s", "s", 1), ("cost_round_bytes", "MB", 1e6),
                                  ("dest_total_deficit_W10", "MB", 1e6),
                                  ("moved_deficit_W10", "MB", 1e6)):
                m, h = mean_ci(ok[col] / sc)
                f.write("- %s: %.3f ± %.3f %s (mean ± 95 %% CI, n = %d)\n" % (col, m, h, unit, len(ok)))
            for name, d in (("fast -> slow (q in 3,4; p in 1,2)",
                             ok[(ok.to_spine >= 3) & (ok.from_spine <= 2)]),
                            ("slow -> fast", ok[(ok.to_spine <= 2) & (ok.from_spine >= 3)]),
                            ("same class", ok[((ok.to_spine <= 2) == (ok.from_spine <= 2))])):
                if len(d) >= 2:
                    m, h = mean_ci(d.delta_s)
                    f.write("- delta_s, %s: %.3f ± %.3f s (n = %d)\n" % (name, m, h, len(d)))
    print(open(os.path.join(a.out, "summary.md")).read())


if __name__ == "__main__":
    main()
