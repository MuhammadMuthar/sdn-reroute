# STATUS (rewritten at the end of every session)

Last session: Chunk 8 (k=4 fat-tree, AI-training rounds) on the laptop,
2026-11-30, branch claude/chunk8-fattree (from claude/chunk7b-compare).
Finish line met: results/ft/summary/chunk8_summary.md and
figures/chunk8_comparison.png (100 of 100 runs, one boot), the fat-tree
damage dataset and models (results/ftdata, results/model/model8-2026-11-30,
models/chunk8) and the held-out-topology test.

Headline: pre-registered decision FAIL. On training-round completion time,
neither cost-aware controller beats Hedera-style or cooldown-only in either
workload; the ML variant is slower than both without the degrade, and with
the degrade every controller that holds moves back (cooldown, formula, ML)
has a worse p99 round than Hedera-style. The damage models do not beat a
constant in cross-validation by our rule, and do not transfer between
topologies.

## What works


- Everything from Chunks 1-6 (rootless Mininet, runner, five controllers,
  matched move / no-move pairs, damage dataset, models, 5-way comparison).
- Chunk 7a: runner schedule keys `spine_delay_ms` and `sysctl` (set and read
  back in every host namespace, logged in meta.json), `--keep-pcaps`;
  `damage_design.py --sysctl --spine-delays --placed-only --flap --alone`;
  `scripts/chunk7_campaign.sh` (feasibility gate per setting, ~12 h);
  `analysis/regime.py` (cells, verdicts, repeated moves, feasibility, figure).
- BBR needs `sudo modprobe tcp_bbr` once per boot (it was loaded on boot
  a4dff7ba).
- Chunk 7b: controllers read link rate and spine delays from the runner;
  cost features delay_ratio_qp, window_ratio_q, q_empty, formula term `ramp`;
  workload longpath_stagger; `scripts/chunk7b_campaign.sh dataset|models|w1|w2`;
  `analysis/chunk7b.py`.
- Tests: `.venv/bin/python -m unittest discover -s tests -t .` (40 pass).
- Chunk 8: topologies/fattree.py + ftlayout.py (k=4, VLAN path label per core,
  proxy ARP in controllers/fabric.py, FABRIC_TOPO=fattree), link-based path
  load in controllers/hedera.py (capacity-normalised; "capacity" and
  "features" commands), experiments/allreduce.py (synchronous rounds),
  fttraffic.py, ftrunner.py, ftmetrics.py, ft_design.py,
  scripts/chunk8_campaign.sh and chunk8_all.sh (detached chain);
  analysis/ft_dataset.py, ft_topology_split.py, chunk8.py;
  damage_model.py --target --formula-gain.

## Key numbers (results/ft/summary/chunk8_summary.md)

Mean round completion time per run (s), mean ± 95 % CI, 10 seeds:

| | ECMP | Hedera-style | cooldown-only | cost formula | cost ML |
|---|---|---|---|---|---|
| W1 ring8 | 2.85 ± 0.25 | 2.40 ± 0.09 | 2.22 ± 0.29 | 2.28 ± 0.29 | 2.61 ± 0.13 |
| W1 moves/run | 0 | 123 | 25 | 50 | 52 |
| W2 + degrade | 3.11 ± 0.46 | 2.91 ± 0.30 | 3.04 ± 0.29 | 3.12 ± 0.24 | 3.09 ± 0.21 |
| W2 p99 round | 3.73 ± 0.60 | 3.88 ± 0.47 | 5.25 ± 0.99 | 4.75 ± 0.27 | 4.86 ± 0.29 |
| W2 moves/run | 0 | 149 | 32 | 56 | 60 |

Paired vs Hedera-style (mean round, s): W1 formula -0.12 [-0.43, 0.18], ML
+0.21 [0.06, 0.35]; W2 formula +0.21 [-0.06, 0.49], ML +0.17 [-0.13, 0.48].
Vs cooldown: W1 formula +0.06 [-0.38, 0.49], ML +0.39 [0.06, 0.71]; W2
formula +0.09 [-0.17, 0.34], ML +0.05 [-0.22, 0.32]. Hedera-style beats ECMP
in W1 (-0.45 [-0.71, -0.20]), not in W2.
Damage dataset: one move's training-time delay -0.07 ± 0.47 s (n 40);
model CV MAE (MB): mean 24.7 ± 8.9, formula 13.6 ± 5.8, gbr 14.4 ± 5.5
(overlapping). Topology split: no estimator beats a constant either way.

## Next

Chunks 4-8 give one consistent answer: predicting reroute damage does not
make a better rerouting controller in these settings, while a plain cooldown
removes most moves at no cost. Remaining time (report due 18 Dec) is best
spent on the write-up: final report with Chunks 6, 7a, 7b and 8, the
negative result stated plainly, and the clean-machine README test (Uswa).

## Open questions for Mutahar

1. Independent recomputation of the Chunk 8 tables from raw receiver files
   by a separate agent before the numbers go into the report?
2. Start the final report now (no more campaigns), or one more experiment?
3. Merge claude/chunk8-fattree (it contains chunk7b-compare and chunk7-regime)?
