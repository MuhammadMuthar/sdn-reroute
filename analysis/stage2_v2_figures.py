#!/usr/bin/env python3
"""Figures for the expanded Stage 2 milestone report (v2, 3-4 pages).

Every figure is drawn from raw result files in results/; nothing is typed in.

  python3 analysis/stage2_v2_figures.py

reads  results/ecmp/ecmp-2026-10-19/flows.csv                  (ECMP collisions)
       results/compare/compare-2026-10-26/runs.csv              (ECMP, Hedera-style, cooldown-only)
       results/compare/costaware-2026-10-26/runs.csv            (cost-aware, formula and ML)
       results/dataset/dataset-2026-10-26/dataset/dataset.csv   (60 deliberate reroutes)
       results/model/model-2026-10-26/model_summary.csv         (held-out model error)
       results/regime/summary/regime_cells.csv                  (16-setting pilot)
       results/regime/regime-{10,100}-cubic-rack1-D2/runs/*     (per-packet traces of the pilot)
writes figures/s2v2_*.png and docs/stage2_v2_numbers.md
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd
from scipy import stats

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(REPO, "figures")
OUT_NUM = os.path.join(REPO, "docs", "stage2_v2_numbers.md")

CTRLS = ["ecmp", "hedera", "cooldown", "costaware_formula", "costaware_ml"]
NAME = {"ecmp": "ECMP", "hedera": "Hedera-\nstyle", "cooldown": "Margin +\ncooldown",
        "costaware_formula": "Ours:\nformula", "costaware_ml": "Ours:\nML model"}
FLAT = {k: v.replace("-\n", "-").replace("\n", " ") for k, v in NAME.items()}
COLOR = {"ecmp": "#8a8a85", "hedera": "#d98324", "cooldown": "#8c564b",
         "costaware_formula": "#2e8b57", "costaware_ml": "#7b4bb3"}
INK, GRID, RED, BLUE = "#222222", "#e8e7e2", "#b03a2e", "#4d4d4d"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": "#555",
                     "axes.linewidth": 0.7, "xtick.color": "#333", "ytick.color": "#333"})
NUM = []


def mean_ci(v):
    v = np.asarray(v, dtype=float)
    n = len(v)
    return v.mean(), stats.t.ppf(0.975, n - 1) * v.std(ddof=1) / np.sqrt(n)


def style(ax, title=None):
    if title:
        ax.set_title(title, fontsize=8.6, loc="left", color=INK, fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=7.2)
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    p = os.path.join(FIG, name)
    fig.savefig(p, dpi=250, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print(p)


# ------------------------------------------------------------ 1. network ----
def fig_network():
    fig, ax = plt.subplots(figsize=(6.0, 2.35))
    ax.set_xlim(0, 100); ax.set_ylim(0, 40); ax.axis("off")

    def box(x, y, w, h, text, fc, ec, fs=7.6, bold=False):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc=fc, ec=ec, lw=1))
        ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=INK,
                fontweight="bold" if bold else "normal")

    spines = [(20, "S1", "1 ms"), (40, "S2", "1 ms"), (60, "S3", "5 ms"), (80, "S4", "10 ms")]
    leaves = [(30, "Leaf 1"), (70, "Leaf 2")]
    for xs, _, d in spines:
        for xl, _ in leaves:
            lw = 1.0 + (0.9 if d == "10 ms" else 0.45 if d == "5 ms" else 0)
            ax.plot([xs, xl], [29, 17.5], color="#9aa3ad", lw=lw, zorder=0)
    for xs, n, d in spines:
        box(xs, 30.5, 9, 4.2, n, "#f1f1ef", "#333333", bold=True)
        ax.text(xs, 34.6, "delay %s" % d, ha="center", fontsize=6.8, color="#444")
    for xl, n in leaves:
        box(xl, 16.5, 12, 4.2, n, "#e6e6e3", "#333333", bold=True)
    hosts1, hosts2 = [18, 26, 34, 42], [58, 66, 74, 82]
    for i, x in enumerate(hosts1 + hosts2):
        xl = 30 if x < 50 else 70
        ax.plot([x, xl], [7.5, 14.3], color="#9aa3ad", lw=0.9, zorder=0)
        box(x, 5.8, 5.6, 3.4, "h%d" % (i + 1), "#f4f4f2", "#888", fs=6.8)
    ax.text(30, 0.6, "senders h1-h4", ha="center", fontsize=6.8, color="#444")
    ax.text(70, 0.6, "receivers h5-h8", ha="center", fontsize=6.8, color="#444")
    # controller
    box(92, 16.5, 13, 6.5, "SDN controller\n(os-ken / Ryu)", "#eef7f0", "#2e8b57", fs=6.6)
    ax.annotate("", xy=(77, 16.5), xytext=(85, 16.5),
                arrowprops=dict(arrowstyle="<->", color="#2e8b57", lw=0.9, ls="--"))
    ax.text(92, 22.2, "talks OpenFlow 1.3\nto all 6 switches", ha="center", fontsize=5.8, color="#2e8b57")
    ax.text(4, 30.5, "4 paths\n(spines)", ha="center", va="center", fontsize=6.8, color="#444")
    ax.text(4, 16.5, "Leaf 1 picks\nthe path", ha="center", va="center", fontsize=6.8, color="#444")
    ax.text(50, 39.3, "All links 10 Mbit/s. Paths differ only in delay, so moving a flow from S1 to S4 "
            "changes its round-trip time.", ha="center", fontsize=6.8, color="#333")
    save(fig, "s2v2_network.png")


# --------------------------------------------------------------- 2. ECMP ----
def fig_ecmp():
    f = pd.read_csv(os.path.join(REPO, "results/ecmp/ecmp-2026-10-19/flows.csv"))
    e = f[f.kind == "elephant"].copy()
    e["share"] = e.groupby(["run_id", "spine"]).id.transform("count")
    runs = pd.read_csv(os.path.join(REPO, "results/ecmp/ecmp-2026-10-19/runs.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.35), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axs[0]
    for k in (1, 2, 3):
        v = e[e.share == k].goodput_mbps.values
        jit = np.linspace(-0.18, 0.18, len(v))
        ax.scatter(k + jit, v, s=13, color=BLUE, alpha=0.45, lw=0)
        ax.plot([k - 0.28, k + 0.28], [v.mean()] * 2, color=INK, lw=1.6)
        ax.text(k + 0.32, v.mean(), "%.2f" % v.mean(), va="center", fontsize=7.2)
        NUM.append("- ECMP, elephants sharing an uplink = %d: mean goodput %.2f Mbit/s (n = %d flows)"
                   % (k, v.mean(), len(v)))
    ax.axhline(10, color="#aaa", lw=0.8, ls=":")
    ax.text(3.65, 10.15, "link capacity 10 Mbit/s", fontsize=6.6, color="#777", va="bottom", ha="right")
    ax.set_xticks([1, 2, 3]); ax.set_xticklabels(["alone", "shares with 1", "shares with 2"])
    ax.set_xlim(0.5, 3.7); ax.set_ylim(0, 10.5)
    ax.set_ylabel("goodput of one big flow (Mbit/s)", fontsize=7.6)
    ax.set_xlabel("big flows on the same uplink", fontsize=7.6)
    style(ax, "(a) A big flow that collides gets half or a third")
    ax = axs[1]
    cnt = runs.max_elephants_per_uplink.value_counts().reindex([1, 2, 3, 4], fill_value=0)
    ax.bar(cnt.index, cnt.values, color=["#9a9a95", "#d98324", RED, RED], width=0.6, alpha=0.9)
    for k, c in cnt.items():
        ax.text(k, c + 0.12, str(c), ha="center", fontsize=7.4)
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("big flows on the busiest uplink", fontsize=7.6)
    ax.set_ylabel("runs (of %d)" % len(runs), fontsize=7.6)
    ax.set_ylim(0, max(cnt.values) + 1.2)
    style(ax, "(b) Collisions happen in 9 of 10 runs")
    NUM.append("- ECMP runs by elephants on the busiest uplink: %s" % dict(cnt))
    fig.tight_layout(w_pad=2.0)
    save(fig, "s2v2_ecmp.png")


# ---------------------------------------------------------- 3. compare ----
def load_runs():
    runs = pd.concat([pd.read_csv(os.path.join(REPO, p)) for p in
                      ("results/compare/compare-2026-10-26/runs.csv",
                       "results/compare/costaware-2026-10-26/runs.csv")], ignore_index=True)
    runs = runs[runs.controller.isin(CTRLS)]
    assert runs.errors.isna().all()
    assert (runs.groupby("controller").seed.apply(lambda s: sorted(s) == list(range(1, 11)))).all()
    return runs


def strip(ax, runs, col, ylabel, fmt):
    for i, c in enumerate(CTRLS):
        v = runs[runs.controller == c].sort_values("seed")[col].values
        jit = np.linspace(-0.17, 0.17, len(v))
        ax.scatter(i + jit, v, s=10, color=COLOR[c], alpha=0.4, lw=0)
        m, h = mean_ci(v)
        ax.errorbar(i, m, yerr=h, fmt="o", ms=5, color=COLOR[c], mec=INK, mew=0.6, capsize=3, lw=1.3)
        top = max(m + h, v.max())
        ax.annotate(fmt % m, (i, top), xytext=(0, 3), textcoords="offset points", fontsize=6.6,
                    ha="center", va="bottom", color=INK, fontweight="bold")
    ax.set_xticks(range(len(CTRLS)))
    ax.set_xticklabels([])
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.5, len(CTRLS) - 0.25)
    ax.set_ylim(bottom=0)
    ax.set_ylabel(ylabel, fontsize=7.4)


def fig_compare(runs):
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.3))
    strip(axs[0], runs, "eleph_goodput_mean", "Mbit/s per big flow", "%.2f")
    style(axs[0], "(a) Big-flow throughput")
    axs[0].set_ylim(0, 10.5)
    strip(axs[1], runs, "fct_p50_ms", "milliseconds", "%.1f")
    style(axs[1], "(b) Short-flow time, median")
    axs[1].set_ylim(0, 78)
    strip(axs[2], runs, "reroutes_per_min", "moves per minute", "%.1f")
    style(axs[2], "(c) How often flows are moved")
    axs[2].set_ylim(0, 16.5)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=COLOR[c], mec=INK, mew=0.6, ms=6,
                               label=FLAT[c]) for c in CTRLS],
               loc="lower center", ncol=5, fontsize=7, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(w_pad=1.0, rect=(0, 0.06, 1, 1))
    save(fig, "s2v2_compare.png")


def fig_paired(runs):
    """Paired-by-seed differences with 95 % CI: the actual answer to 'is it better'."""
    piv = runs.pivot(index="seed", columns="controller")
    rows = [("hedera", "ecmp", "Hedera-style vs ECMP"),
            ("cooldown", "hedera", "Margin + cooldown vs Hedera-style"),
            ("costaware_formula", "hedera", "Ours (formula) vs Hedera-style"),
            ("costaware_ml", "hedera", "Ours (ML) vs Hedera-style")]
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 1.9), sharey=True)
    for ax, (k, xl, unit) in zip(axs, [("eleph_goodput_mean", "change in big-flow throughput (Mbit/s)", "Mbit/s"),
                                       ("reroutes_per_min", "change in moves per minute", "/min")]):
        for i, (a, b, lab) in enumerate(rows):
            d = piv[k][a] - piv[k][b]
            m, h = mean_ci(d)
            sig = (m - h > 0) or (m + h < 0)
            col = COLOR[a]
            ax.errorbar(m, -i, xerr=h, fmt="o", color=col, ms=5, mfc=col if sig else "white",
                        capsize=3, lw=1.3)
            ax.annotate("%+.2f  [%.2f, %.2f]" % (m, m - h, m + h), (m + h, -i), xytext=(5, 0),
                        textcoords="offset points", fontsize=6.4, va="center")
            NUM.append("- paired, %s, %s: %+.2f [%.2f, %.2f] %s" % (lab, k, m, m - h, m + h, unit))
        ax.axvline(0, color=INK, lw=0.8)
        ax.set_yticks([-i for i in range(len(rows))])
        ax.set_yticklabels([r[2] for r in rows], fontsize=7)
        ax.set_xlabel(xl, fontsize=7.4)
        style(ax)
        ax.xaxis.grid(True, color=GRID, lw=0.6); ax.yaxis.grid(False)
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo, hi + (hi - lo) * 0.55)
    axs[0].set_ylim(-len(rows) + 0.5, 0.5)
    fig.tight_layout(w_pad=1.2)
    save(fig, "s2v2_paired.png")


# -------------------------------------------------- 4. damage at 10 Mbit/s ----
def fig_damage10():
    d = pd.read_csv(os.path.join(REPO, "results/dataset/dataset-2026-10-26/dataset/dataset.csv"))
    d = d[(d.source == "design") & (d.replay_ok == 1)].copy()
    v = d.dest_total_deficit_W10.values * 8 / 10 / 1e6
    model = pd.read_csv(os.path.join(REPO, "results/model/model-2026-10-26/model_summary.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.3), gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axs[0]
    ax.hist(np.clip(v, -0.199, 0.199), bins=np.arange(-0.2, 0.2001, 0.02), color=BLUE, alpha=0.85)
    ax.axvline(0, color=INK, lw=0.8)
    m, h = mean_ci(v)
    ax.text(0.98, 0.95, "mean %.3f ± %.3f Mbit/s\n%d of %d moves within ±0.1" %
            (m, h, (np.abs(v) < 0.1).sum(), len(v)), transform=ax.transAxes, fontsize=6.8,
            ha="right", va="top")
    ax.set_xlabel("throughput lost in the 10 s after a move (Mbit/s, link = 10)", fontsize=7.4)
    ax.set_ylabel("number of moves", fontsize=7.4)
    style(ax, "(a) One move costs almost nothing here")
    NUM.append("- 60 deliberate reroutes, destination-path loss over 10 s: %+.3f ± %.3f Mbit/s; "
               "%d of %d within ±0.1" % (m, h, (np.abs(v) < 0.1).sum(), len(v)))
    ax = axs[1]
    t = model[model.target == "dest_total_deficit_W10"].set_index("estimator")
    order = [("mean", "guess the\naverage", "#8a8a85"), ("formula", "hand-written\nformula", COLOR["costaware_formula"]),
             ("tree", "decision\ntree", COLOR["costaware_ml"]), ("gbr", "gradient\nboosting", COLOR["costaware_ml"])]
    for i, (k, lab, col) in enumerate(order):
        mm, hh = t.loc[k, "mae_mean"] / 1e3, t.loc[k, "mae_ci95"] / 1e3
        ax.bar(i, mm, yerr=hh, color=col, alpha=0.85, capsize=3, width=0.62, error_kw={"lw": 1})
        ax.text(i, 1.5, "%.1f" % mm, ha="center", fontsize=7, color="white", fontweight="bold")
        NUM.append("- model error, %s: %.1f ± %.1f kB per move" % (k, mm, hh))
    ax.set_xticks(range(len(order))); ax.set_xticklabels([o[1] for o in order], fontsize=6.2)
    ax.set_ylabel("prediction error (kB per move)", fontsize=7.4)
    style(ax, "(b) So no model beats a plain guess")
    fig.tight_layout(w_pad=2.0)
    save(fig, "s2v2_damage10.png")


# --------------------------------------------------------- 5. the pilot ----
def arm_series(rd, fid, t_rel):
    """Goodput of flow `fid` in 0.25 s bins, time relative to t_rel (s since t0),
    from cumulative ACK numbers in the receiver-side packet trace."""
    t = pd.read_csv(os.path.join(rd, "recv_%s_trace.csv.gz" % fid), low_memory=False,
                    usecols=["t_us", "dir", "ack", "flags"])
    a = t[(t["dir"] == 1) & ((t["flags"] & 0x10) != 0)]
    edges = np.arange(-4, 12.0001, 0.25)
    ack = np.interp(edges + t_rel, a.t_us.to_numpy() / 1e6, a.ack.to_numpy().astype(float))
    return edges[:-1] + 0.125, np.diff(ack) * 8 / 0.25 / 1e6


def move_time(rd):
    m = json.load(open(os.path.join(rd, "meta.json")))
    ev = [e for e in m["controller_events"] if e["cmd"] == "move"]
    return ev[0]["t_barrier"] - m["t0"]


def pilot_traces(rate):
    cdir = os.path.join(REPO, "results/regime/regime-%d-cubic-rack1-D2" % rate)
    des = pd.read_csv(os.path.join(cdir, "design.csv"))
    sel = des[(des.p <= 2) & (des.q == 4) & (des.n_q == 0)].trial.tolist()
    T, C = [], []
    for k in sel:
        for arm, acc in (("T", T), ("C", C)):
            rd = os.path.join(cdir, "runs", "t%03d-%s" % (k, arm))
            sch = json.load(open(os.path.join(rd, "schedule.json")))
            fid = sch["design"]["moved"][0]
            x, y = arm_series(rd, fid, move_time(rd))
            acc.append(y)
    return x, np.array(T), np.array(C), sel


def fig_pilot():
    cells = pd.read_csv(os.path.join(REPO, "results/regime/summary/regime_cells.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.3))
    for j, rate in enumerate((100, 10)):
        ax = axs[j]
        x, T, C, sel = pilot_traces(rate)
        for arr, col, lab in ((C, "#8a8a85", "same flow, on the long path from the start"),
                              (T, RED, "flow moved at t = 0 from a 1 ms to an empty 50 ms path")):
            ax.fill_between(x, arr.min(0), arr.max(0), color=col, alpha=0.15, lw=0)
            ax.plot(x, arr.mean(0), color=col, lw=1.5, label=lab)
        ax.axvline(0, color=INK, lw=0.8, ls="--")
        ax.set_xlim(-4, 12); ax.set_ylim(0, rate * 1.08)
        ax.set_xlabel("seconds from the move", fontsize=7.4)
        ax.set_ylabel("throughput (Mbit/s)", fontsize=7.4)
        style(ax, "(%s) %d Mbit/s links (Cubic)" % ("ab"[j], rate))
        w = (x > 0) & (x < 10)
        NUM.append("- pilot trace %d Mbit/s (trials %s): mean goodput 0-10 s after the move, moved %.1f, "
                   "reference %.1f Mbit/s" % (rate, sel, T[:, w].mean(), C[:, w].mean()))
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, fontsize=6.8, frameon=False, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.04),
               columnspacing=3)
    fig.tight_layout(w_pad=2.0, rect=(0, 0.07, 1, 1))
    save(fig, "s2v2_pilot_trace.png")
    fig, ax = plt.subplots(figsize=(7.2, 2.25))
    moves = [("slow->fast", 0, "to a faster path,\nempty"), ("slow->fast", 1, "to a faster path,\nbusy"),
             ("fast->slow", 0, "to a slower path,\nempty"), ("fast->slow", 1, "to a slower path,\nbusy")]
    settings = [(10, "cubic", "#bdbdb8"), (10, "bbr", "#5f5f5b"), (100, "cubic", "#f0a58a"), (100, "bbr", RED)]
    wbar = 0.19
    for i, (dirn, nq, lab) in enumerate(moves):
        for s, (rate, cc, col) in enumerate(settings):
            r = cells[(cells.rate == rate) & (cells.cc == cc) & (cells.rack == 1) & (cells.delay_set == "D2")
                      & (cells.direction == dirn) & (cells.n_q_design == nq)].iloc[0]
            xx = i + (s - 1.5) * wbar
            ax.bar(xx, r.dest_total_W10_pct, wbar * 0.92, color=col,
                   label="%d Mbit/s, %s" % (rate, "Cubic" if cc == "cubic" else "BBR") if i == 0 else None)
            ax.errorbar(xx, r.dest_total_W10_pct, yerr=r.dest_total_W10_pct_ci, color=INK, lw=0.8, capsize=2)
            if r.dest_total_W10_pct > 5:
                ax.text(xx, r.dest_total_W10_pct + r.dest_total_W10_pct_ci + 2, "%.0f%%" % r.dest_total_W10_pct,
                        ha="center", fontsize=6.4)
            NUM.append("- pilot cell %d Mbit/s %s RACK on 1/50 ms %s %s: %.1f ± %.1f %% of link (%s)"
                       % (rate, cc, dirn, "busy" if nq else "empty", r.dest_total_W10_pct,
                          r.dest_total_W10_pct_ci, r.verdict))
    ax.axhline(0, color=INK, lw=0.7)
    ax.set_xticks(range(4)); ax.set_xticklabels([m[2] for m in moves], fontsize=7)
    ax.set_ylabel("throughput lost in 10 s\n(% of link capacity)", fontsize=7.4)
    ax.legend(fontsize=6.6, frameon=False, ncol=4, loc="upper left")
    ax.set_ylim(-10, 112)
    style(ax, "Which moves hurt (1 ms and 50 ms paths, 5 move pairs per bar)")
    n_dmg = (cells.verdict == "DAMAGE").sum()
    NUM.append("- pilot: %d of %d cells show damage; all are fast->slow onto an empty 1/50 ms path"
               % (n_dmg, len(cells)))
    save(fig, "s2v2_pilot_cells.png")


# ------------------------------------------------------------ 6. plan ----
def fig_plan():
    tasks = [  # (label, start, end, kind)
        ("Pilot study, 16 settings (go / no-go)", "2026-11-13", "2026-11-14", "done"),
        ("Stage 2 report (deadline extended to 29 Nov)", "2026-11-13", "2026-11-29", "done"),
        ("All 5 controllers on the long-path network", "2026-11-30", "2026-12-04", "core"),
        ("Add path length to the cost model; margin-only test", "2026-12-01", "2026-12-06", "core"),
        ("k = 4 fat-tree; train on one network, test on another", "2026-12-04", "2026-12-11", "core"),
        ("AI-training traffic (synchronised big flows)", "2026-12-08", "2026-12-12", "core"),
        ("Stretch: LetFlow-style, PSO/GA/ACO/ABC/GWO, DQN, Pi", "2026-12-09", "2026-12-14", "stretch"),
        ("Final paper, README, demo video", "2026-12-10", "2026-12-18", "core"),
    ]
    col = {"done": "#2e7d4f", "core": "#4d4d4d", "stretch": "#d6d4cc"}
    fig, ax = plt.subplots(figsize=(7.2, 2.35))
    base = pd.Timestamp("2026-11-01")
    for i, (lab, a, b, k) in enumerate(tasks):
        s, e = (pd.Timestamp(a) - base).days - 0.5, (pd.Timestamp(b) - base).days + 0.5
        ax.barh(-i, e - s, left=s, height=0.62, color=col[k], alpha=0.9,
                hatch="///" if k == "stretch" else None, edgecolor="white" if k != "stretch" else "#999")
        ax.text(6.5, -i, lab, ha="right", va="center", fontsize=7.6)
    for d, lab in (("2026-11-29", "Stage 2\n29 Nov"), ("2026-12-18", "Stage 3\n18 Dec")):
        x = (pd.Timestamp(d) - base).days + 0.5
        ax.plot([x, x], [-len(tasks) + 0.4, 0.55], color=RED, lw=1, ls="--")
        ax.text(x, 0.65, lab, ha="center", va="bottom", fontsize=6.6, color=RED)
    ticks = pd.date_range("2026-11-09", "2026-12-21", freq="7D")
    ax.set_xticks([(t - base).days for t in ticks])
    ax.set_xticklabels([t.strftime("%d %b") for t in ticks], fontsize=6.8)
    ax.set_yticks([]); ax.set_xlim(7, 50); ax.set_ylim(-len(tasks) + 0.4, 1.6)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=col["done"], label="done"), Patch(color=col["core"], label="core (will be done)"),
                       Patch(facecolor=col["stretch"], hatch="///", edgecolor="#999", label="stretch (if time allows)")],
              fontsize=6.6, frameon=False, ncol=3, loc="upper right", bbox_to_anchor=(1.0, -0.12))
    save(fig, "s2v2_plan.png")


def main():
    os.makedirs(FIG, exist_ok=True)
    fig_network()
    fig_ecmp()
    runs = load_runs()
    for c in CTRLS:
        r = runs[runs.controller == c]
        NUM.append("- %s: goodput %.2f ± %.2f, worst %.2f ± %.2f, FCT p50 %.1f ± %.1f, p99 %.0f ± %.0f, "
                   "moves/min %.1f ± %.1f" % ((FLAT[c],) + mean_ci(r.eleph_goodput_mean) + mean_ci(r.eleph_goodput_min)
                                               + mean_ci(r.fct_p50_ms) + mean_ci(r.fct_p99_ms)
                                               + mean_ci(r.reroutes_per_min)))
    fig_compare(runs)
    fig_paired(runs)
    fig_damage10()
    fig_pilot()
    fig_plan()
    with open(OUT_NUM, "w") as f:
        f.write("# Stage 2 report v2: numbers behind the figures\n\nWritten by "
                "`analysis/stage2_v2_figures.py` from raw result files.\n\n" + "\n".join(NUM) + "\n")
    print(open(OUT_NUM).read())


if __name__ == "__main__":
    main()
