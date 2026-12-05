"""Chunk 9 estimators of the net value V of a move (Mbit/s of elephant goodput
over 10 s, whole network, move minus stay), shared by controllers/value.py and
analysis/value_model.py. FormulaValue is stdlib only."""

import json

from controllers import valuefeat

LINK_MBPS = 100.0


class FormulaValue:
    """Hand-written terms (fixed before any Chunk 9 data), least-squares
    coefficients: the share of the link the greedy rule expects to gain or
    lose, the window ramp onto an empty longer path (Chunk 7a), the delay
    change, the occupancy of both paths, and a shallow queue on a long path."""
    TERMS = ["const", "gain_pos", "gain_neg", "ramp", "slower", "faster", "n_p", "n_q",
             "rate", "shallow_slow"]
    name = "formula"

    def __init__(self, coef=None, path=None):
        if path:
            with open(path) as fh:
                coef = json.load(fh)["coef"]
        self.coef = dict.fromkeys(self.TERMS, 0.0)
        self.coef.update(coef or {})

    @staticmethod
    def terms(x):
        g = min(x["gain"], 1.0 - x["r"])
        slower = max(x["d_q"] - x["d_p"], 0.0) / 50.0
        faster = max(x["d_p"] - x["d_q"], 0.0) / 50.0
        return dict(const=1.0, gain_pos=max(g, 0.0), gain_neg=min(g, 0.0),
                    ramp=x["q_empty"] * max(0.0, 1.0 - x["r"] * x["d_p"] / x["d_q"])
                    * (x["d_q"] / 50.0),
                    slower=slower * x["r"], faster=faster * (1.0 - x["r"]),
                    n_p=x["n_p"], n_q=x["n_q"], rate=x["r"],
                    shallow_slow=max(0.0, 1.0 - x["queue_over_bdp_q"]) * x["q_empty"])

    def predict_many(self, xs):
        return [sum(self.coef[k] * v for k, v in self.terms(x).items()) * LINK_MBPS for x in xs]


class ModelValue:
    """The gbr saved by analysis/value_model.py (imports sklearn lazily)."""
    name = "ml"

    def __init__(self, path):
        import joblib
        saved = joblib.load(path)
        if saved["features"] != valuefeat.FEATURES:
            raise ValueError("model trained on other features")
        self.model = saved["model"]

    def predict_many(self, xs):
        import numpy as np
        return [float(v) for v in self.model.predict(np.array([valuefeat.vector(x) for x in xs]))]
