#!/usr/bin/env python3
"""Chunk 9: one row per move arm of the value campaigns (LOG.md 2026-12-05).

  V     all elephants' bytes acked in the 10 s from the flow-mod's barrier
        reply, move run minus the state's sham run S, as Mbit/s (positive = the
        move helped). From the senders' ss logs (bytes_acked, 100 ms).
  dRetr retransmitted segments of the elephant sockets over the same window,
        move minus S.
  features controllers/valuefeat.py applied to the move run's own monitor
        rounds, the last one before the flow-mod.

  .venv/bin/python analysis/value_dataset.py --camp DIR [--camp DIR ...] --out F.csv
"""

import argparse
import glob
import gzip
import json
import os
import re
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from controllers import valuefeat  # noqa: E402

W = 10.0
ACKED = re.compile(r"\bbytes_acked:(\d+)")
RETR = re.compile(r"\bretrans:\d+/(\d+)")


def _open(p):
    if not os.path.exists(p) and os.path.exists(p + ".gz"):
        p += ".gz"
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)


def sockets(rd, sched):
    """{elephant id: array (t epoch, bytes_acked, retrans total)}."""
    out = {}
    for e in sched["elephants"]:
        rows, t, mine = [], None, False
        with _open(os.path.join(rd, "ss_%s.log" % e["src"])) as fh:
            for line in fh:
                if line.startswith("T "):
                    t = float(line.split()[1])
                elif line[:1] not in ("\t", " "):
                    parts = line.split()
                    mine = len(parts) >= 4 and parts[3].rsplit(":", 1)[-1] == str(e["sport"])
                elif mine and t is not None:
                    a = ACKED.search(line)
                    if a:
                        r = RETR.search(line)
                        rows.append((t, int(a.group(1)), int(r.group(1)) if r else 0))
        out[e["id"]] = np.array(rows, float)
    return out


def window(rd, sched, meta):
    """(bytes, retransmissions) of all elephants in [tm, tm + W); None if a
    socket is missing or the log ends early."""
    rep = meta["moves"][0]["reply"]
    tm = rep["t_barrier"]
    total = retr = 0.0
    for fid, s in sockets(rd, sched).items():
        if len(s) < 2 or s[-1, 0] < tm + W:
            return None
        b = np.interp([tm, tm + W], s[:, 0], s[:, 1], left=0.0)
        c = np.interp([tm, tm + W], s[:, 0], s[:, 2], left=0.0)
        total += b[1] - b[0]
        retr += c[1] - c[0]
    return total, retr


def pre_features(rd, sched, meta, q):
    """valuefeat features of E1 -> q from the last monitor round before the
    flow-mod; None if the monitor had not seen E1 as an elephant on p."""
    des = sched["design"]
    e1 = {e["id"]: e for e in sched["elephants"]}["E1"]
    key = (e1["src_ip"], e1["dst_ip"], int(e1["sport"]), int(e1["dport"]))
    left = {ip for n, ip in sched["hosts"].items() if int(n[1:]) <= meta["hosts_per_leaf"]}
    link = float(meta["mbps"])
    tr, last = valuefeat.Tracker(link), None
    tm = meta["moves"][0]["reply"]["t_barrier"]
    with _open(os.path.join(rd, "policy_log.jsonl")) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("kind") != "round" or r["t"] >= tm - 0.005:
                continue
            flows = []
            for f in r["flows"]:
                g = f["flow"]
                flows.append(dict(key=(g["src"], g["dst"], int(g["sport"]), int(g["dport"])),
                                  leaf=1 if g["src"] in left else 2, rate=f["rate"], path=f["path"]))
            tr.update(r["t"], flows)
            last = (r, flows)
    if last is None:
        return None
    r, flows = last
    me = [f for f in flows if f["key"] == key]
    if not me or me[0]["path"] != des["p"] or me[0]["rate"] < valuefeat.ELEPHANT_SHARE * link:
        return None
    U = {int(k): float(v) for k, v in r["U"]["1"].items()}
    return tr.features(r["t"], me[0], q, flows, U, meta["spine_delay_ms"], meta["queue_pkts"])


def build(camps):
    rows, dropped = [], []
    for camp in camps:
        states = {}
        for rd in sorted(glob.glob(os.path.join(camp, "runs", "*"))):
            if os.path.exists(os.path.join(rd, "run_flows.csv")):
                s = json.load(open(os.path.join(rd, "schedule.json")))
                states.setdefault(s["design"]["state"], {})[s["design"]["arm"]] = (rd, s)
        for k, arms in sorted(states.items()):
            name = "%s/s%03d" % (os.path.basename(camp), k)
            if "S" not in arms or len(arms) < 3:
                dropped.append((name, "incomplete"))
                continue
            data, why = {}, None
            for arm, (rd, s) in arms.items():
                meta = json.load(open(os.path.join(rd, "meta.json")))
                if meta.get("errors"):
                    why = "run error"
                    break
                win = window(rd, s, meta)
                if win is None:
                    why = "socket missing or short"
                    break
                feat = None
                if arm != "S":
                    feat = pre_features(rd, s, meta, s["design"]["q"])
                    if feat is None:
                        why = "monitor had not seen E1 on p"
                        break
                data[arm] = (win, feat, s, meta)
            if why:
                dropped.append((name, why))
                continue
            (bs, rs) = data["S"][0]
            for arm, ((b, r), feat, s, meta) in data.items():
                if arm == "S":
                    continue
                rows.append(dict(group=name, camp=os.path.basename(camp), state=k, arm=arm,
                                 seed=s["seed"], queue=meta["queue_pkts"], boot=meta["boot_id"],
                                 p=s["design"]["p"], q=s["design"]["q"],
                                 V=(b - bs) * 8 / W / 1e6, dRetr=r - rs,
                                 S_goodput=bs * 8 / W / 1e6, **feat))
    return pd.DataFrame(rows), dropped


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--camp", action="append", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    df, dropped = build(a.camp)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    df.to_csv(a.out, index=False)
    pd.DataFrame(dropped, columns=["state", "why"]).to_csv(a.out[:-4] + "_dropped.csv", index=False)
    print("%d rows from %d states, %d states dropped" %
          (len(df), df.group.nunique() if len(df) else 0, len(dropped)))
    for w in sorted({w for _, w in dropped}):
        print("  %s: %d" % (w, sum(1 for _, x in dropped if x == w)))
    if len(df):
        print(df[["V", "dRetr", "S_goodput"]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
