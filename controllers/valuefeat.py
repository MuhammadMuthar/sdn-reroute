"""Chunk 9 (LOG.md 2026-12-05): controller-visible features of one candidate
move (flow, p -> q), the same code offline (analysis/value_dataset.py, from the
monitor's round records) and live (controllers/value.py). Stdlib only.

A flow is a dict(key, leaf, rate, path) with rate in Mbit/s over the last poll.
Rates and loads are divided by the link rate.
"""

import collections

ELEPHANT_SHARE = 0.10        # of the link, as controllers/hedera.py
HIST = 3                     # polls of rate history

FEATURES = ["r", "r_mean", "r_trend", "age_s", "U_p", "U_q", "gain", "rest_p",
            "n_p", "n_q", "sum_p", "sum_q", "max_p", "max_q", "min_q",
            "d_p", "d_q", "d_ratio", "window_ratio", "q_empty", "queue_pkts",
            "queue_over_bdp_q", "n_eleph", "n_empty", "U_other_min", "r_over_fair"]


class Tracker:
    """Per-flow history across polling rounds: last HIST rates, first time seen
    as an elephant."""

    def __init__(self, link):
        self.link = float(link)
        self.rates = {}
        self.first = {}

    def update(self, t, flows):
        seen = set()
        for f in flows:
            k = f["key"]
            seen.add(k)
            self.rates.setdefault(k, collections.deque(maxlen=HIST)).append(float(f["rate"]))
            if k not in self.first and f["rate"] >= ELEPHANT_SHARE * self.link:
                self.first[k] = t
        for k in list(self.rates):
            if k not in seen:
                del self.rates[k]

    def features(self, t, flow, q, flows, U, delays, queue_pkts):
        """flows: every flow of this round; U: {spine k: Mbit/s} of flow's
        ingress leaf; delays: configured one-way ms per spine (index k - 1)."""
        link, key, p = self.link, flow["key"], flow["path"]
        r = float(flow["rate"])
        el = [f for f in flows if f["leaf"] == flow["leaf"] and f["path"] is not None
              and f["rate"] >= ELEPHANT_SHARE * link]
        on = lambda k: [f["rate"] / link for f in el if f["path"] == k and f["key"] != key]
        op, oq = on(p), on(q)
        h = list(self.rates.get(key) or [r])
        d_p, d_q = float(delays[p - 1]), float(delays[q - 1])
        bdp_q = link * 1e6 / 8.0 * 2.0 * d_q / 1e3 / 1500.0          # packets
        other = [U[k] / link for k in U if k not in (p, q)]
        n_empty = sum(1 for k in U if not [f for f in el if f["path"] == k and f["key"] != key])
        return dict(
            r=r / link, r_mean=sum(h) / len(h) / link, r_trend=(h[-1] - h[0]) / link,
            age_s=t - self.first.get(key, t),
            U_p=U[p] / link, U_q=U[q] / link, gain=(U[p] - U[q] - r) / link,
            rest_p=(U[p] - r) / link,
            n_p=len(op), n_q=len(oq), sum_p=sum(op), sum_q=sum(oq),
            max_p=max(op) if op else 0.0, max_q=max(oq) if oq else 0.0,
            min_q=min(oq) if oq else 0.0,
            d_p=d_p, d_q=d_q, d_ratio=d_q / d_p,
            window_ratio=r * d_p / (link * d_q), q_empty=0.0 if oq else 1.0,
            queue_pkts=float(queue_pkts), queue_over_bdp_q=queue_pkts / bdp_q,
            n_eleph=len(el), n_empty=n_empty,
            U_other_min=min(other) if other else 0.0,
            r_over_fair=(r / link) * (len(op) + 1))


def vector(x):
    return [float(x[k]) for k in FEATURES]
