"""Chunk 8 scenarios and the seeded schedule for the k=4 fat-tree (pre-
registration: LOG.md 2026-11-30). Same contract as experiments/traffic.py:
make_schedule(scenario, seed) uses only its own random.Random(seed), so a
scenario + seed always gives the same schedule (schedule_sha256 checks it).

  ring8          8 workers, one per edge (its first host), in a seeded ring in
                 which consecutive workers sit in different pods; each sends
                 round_bytes per round to the next over one persistent TCP
                 connection (experiments/allreduce.py). 4 background elephants
                 (iperf3, paced) from the second host of 4 seeded edges to the
                 second host of an edge in another pod.
  ring8_degrade  ring8 + at t = 20 s the uplink a11 -> c1 drops to 20 Mbit/s.
"""

import copy
import random

from experiments.traffic import schedule_sha256  # noqa: F401  (same hashing)
from topologies.ftlayout import (DEFAULT_CORE_DELAY_MS, edge_pj, host_ip, layout,
                                 link_name)

RING_DPORT0 = 6001
BG_DPORT0 = 5201

SCENARIOS = {
    "ring8": dict(duration=60, warmup=5.0, round_bytes=12_500_000, gap=0.3,
                  n_bg=4, bg_start=[0.0, 3.0], bg_pacing="40M",
                  sport_range=[40001, 40999], degrade=None),
}
SCENARIOS["ring8_degrade"] = dict(
    SCENARIOS["ring8"], degrade=dict(at=20.0, agg=[1, 1], port=3, mbps=20.0))


def worker_host(e, h=1):
    p, j = edge_pj(e)
    return (p - 1) * 4 + (j - 1) * 2 + h


def pod(e):
    return edge_pj(e)[0]


def make_schedule(scenario, seed, name=None):
    sc = copy.deepcopy(SCENARIOS[scenario] if isinstance(scenario, str) else scenario)
    rng = random.Random(seed)
    lay = layout()
    edges = sorted(lay["leaf_dpid"])
    while True:                              # ring with every hop between pods
        order = edges[:]
        rng.shuffle(order)
        if all(pod(order[i]) != pod(order[(i + 1) % 8]) for i in range(8)):
            break
    sports = rng.sample(range(sc["sport_range"][0], sc["sport_range"][1] + 1),
                        8 + sc["n_bg"])
    ring = []
    for i in range(8):
        s, d = worker_host(order[i]), worker_host(order[(i + 1) % 8])
        ring.append(dict(id="R%d" % (i + 1), src="h%d" % s, dst="h%d" % d,
                         src_ip=host_ip(s), dst_ip=host_ip(d), src_edge=order[i],
                         dst_edge=order[(i + 1) % 8], sport=sports[i],
                         dport=RING_DPORT0 + i))
    bg_src = rng.sample(edges, sc["n_bg"])
    used_dst = set()
    bg = []
    for i, e in enumerate(bg_src):
        cand = [x for x in edges if pod(x) != pod(e) and x not in used_dst]
        d = rng.choice(cand)
        used_dst.add(d)
        s_h, d_h = worker_host(e, 2), worker_host(d, 2)
        start = round(rng.uniform(*sc["bg_start"]), 3)
        bg.append(dict(id="B%d" % (i + 1), src="h%d" % s_h, dst="h%d" % d_h,
                       src_ip=host_ip(s_h), dst_ip=host_ip(d_h), src_edge=e, dst_edge=d,
                       sport=sports[8 + i], dport=BG_DPORT0 + i, start=start,
                       duration=int(sc["duration"] - start), pacing=sc["bg_pacing"]))
    deg = None
    if sc["degrade"]:
        g = sc["degrade"]
        dpid = lay["agg_dpid"][tuple(g["agg"])]
        deg = dict(at=g["at"], dpid=dpid, port=g["port"], mbps=g["mbps"],
                   intf=link_name(lay, dpid, g["port"]))
    return dict(scenario=name or (scenario if isinstance(scenario, str) else "custom"),
                condition="", seed=seed, topo="fattree", duration=sc["duration"],
                warmup=sc["warmup"], round_bytes=sc["round_bytes"], gap=sc["gap"],
                ring=ring, elephants=bg, degrade=deg, pins=[], moves=[], probes=[],
                spine_delay_ms=list(DEFAULT_CORE_DELAY_MS), sysctl={})
