"""Chunk 9 value controllers: the Hedera-style monitor, elephant threshold and
candidate order, with another decision. For each elephant, the net value V of
moving it to every other spine is predicted (controllers/valuecost.py); it is
moved to the best one if V_hat > theta and it has not been moved for 5 s.

  VALUE_ESTIMATOR  ml (value_gbr.joblib) | formula (value_formula.json)
  COST_MODEL_DIR   directory with the model and theta.json (runner --cost-models)

theta.json: {"ml": Mbit/s, "formula": Mbit/s}. A missing file stops the
controller. Every move logs hedera's feature record plus value_hat and the
prediction for every path; rounds where the greedy rule would have moved a flow
that this rule held are logged as kind "held".
"""

import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from controllers import valuecost, valuefeat  # noqa: E402
from controllers.hedera import HederaController  # noqa: E402

T_COOL_S = 5.0


class ValueController(HederaController):
    APP_NAME = "value"
    POLICY = "value"
    POLICIES = ("none", "value")
    ESTIMATOR = "ml"

    def __init__(self, *args, **kwargs):
        d = os.environ.get("COST_MODEL_DIR") or os.path.join(REPO, "models", "chunk9")
        kind = os.environ.get("VALUE_ESTIMATOR", self.ESTIMATOR)
        with open(os.path.join(d, "theta.json")) as fh:
            self.theta = float(json.load(fh)[kind])
        self.est = (valuecost.ModelValue(os.path.join(d, "value_gbr.joblib")) if kind == "ml"
                    else valuecost.FormulaValue(path=os.path.join(d, "value_formula.json")))
        self.queue_pkts = int(os.environ["FABRIC_QUEUE_PKTS"])
        self.tracker = None
        super().__init__(*args, **kwargs)
        if self.ft:
            raise ValueError("value controllers are leaf-spine only")
        self._log(dict(kind="estimator", estimator=kind, theta_mbps=self.theta,
                       t_cool_s=T_COOL_S, model_dir=d, queue_pkts=self.queue_pkts))

    def _flowdicts(self):
        return [dict(key=fl.key, leaf=fl.leaf, rate=fl.rate, path=fl.path)
                for fl in self.flows.values() if fl.rate >= self.LOG_MIN_MBPS]

    def _decide(self, now):
        if self.policy == "none":
            return []
        if self.tracker is None:
            self.tracker = valuefeat.Tracker(self.LINK_MBPS)
        self.tracker.update(now, self._flowdicts())
        U = self._view()
        cands = self._candidates(U)
        cands.sort(key=lambda fl: (-self._loads(fl, U)[fl.path], -fl.rate, fl.key))
        moves, held = [], []
        for fl in cands:
            u = self._loads(fl, U)
            p = fl.path
            flows = self._flowdicts()
            me = dict(key=fl.key, leaf=fl.leaf, rate=fl.rate, path=p)
            qs = [k for k in sorted(u) if k != p]
            t0 = time.perf_counter()
            vs = self.est.predict_many(
                [self.tracker.features(now, me, q, flows, u, self.delay_ms, self.queue_pkts)
                 for q in qs])
            dt_ms = (time.perf_counter() - t0) * 1e3
            v, q = max(zip(vs, qs), key=lambda x: (x[0], -u[x[1]], -x[1]))
            cool = fl.t_last_move is None or now - fl.t_last_move >= T_COOL_S
            feat = self._feature(fl, u, q, now, self._candidates(U))
            feat.update(value_hat=v, theta=self.theta, decision_ms=dt_ms,
                        values={str(k): x for k, x in zip(qs, vs)})
            if not (cool and v > self.theta):
                if self._feature(fl, u, None, now, self._candidates(U))["gain_mbps"] > 0:
                    held.append(dict(feat, why="cooling" if not cool else "value<=theta"))
                continue
            feat["why"] = "value>theta"
            rep = self.set_path(fl.f, q, modify=fl.pinned is not None, origin="policy",
                                extra=dict(round=self.round, from_spine=p))
            feat["reply"] = rep
            moves.append(feat)
            if rep.get("ok"):
                fl.pinned, fl.path, fl.path_src = q, q, "pin"
                fl.n_moves += 1
                fl.t_last_move = now
                fl.moves.append((now, p, q))
                self._shift(fl, p, q, U)
            self.logger.info("round %d: move %s s%d -> s%d (r=%.2f, v=%.2f) ok=%s",
                             self.round, fl.key, p, q, fl.rate, v, rep.get("ok"))
        if held:
            self._log(dict(kind="held", round=self.round, t=now, held=held))
        return moves
