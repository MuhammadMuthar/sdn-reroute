# STATUS (rewritten at the end of every session)

Last session: Chunk 7b (five-controller comparison with a 1/1/20/50 ms
spine-delay gap) on the laptop; campaign run 2026-11-15 on boot a4dff7ba,
analysed and committed 2026-11-30, branch claude/chunk7b-compare.
Finish line met: results/compare7b/summary/chunk7b_summary.md (+ csv) and
figures/chunk7b_comparison.png; 100 of 100 runs ok, no exclusions.

Headline: in the regime where Chunk 7a measured real reroute damage, the
cost-aware controllers (formula and ML) do NOT beat Hedera-style on elephant
goodput: every paired contrast's CI includes 0 in both workloads. They do
make fewer moves (W1: 10.4 and 8.2 vs 15.4 per run) and fewer moves onto an
empty long path, but a plain cooldown cuts moves further (5.4) with the same
goodput. All four rerouting controllers beat ECMP (P1 supported).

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

## Key numbers (results/compare7b/summary/chunk7b_summary.md)

100 Mbit/s, delays 1/1/20/50 ms, cubic, RACK on, seeds 1-10, mean ± 95 % CI.

| | ECMP | Hedera-style | cooldown-only | cost-aware formula | cost-aware ML |
|---|---|---|---|---|---|
| W1 goodput / elephant (Mbit/s) | 54.2 ± 7.7 | 65.1 ± 4.1 | 65.9 ± 4.2 | 64.1 ± 3.8 | 66.2 ± 5.0 |
| W1 reroutes per run | 0 | 15.4 | 5.4 | 10.4 | 8.2 |
| W2 goodput / elephant (Mbit/s) | 63.5 ± 8.0 | 87.4 ± 2.7 | 86.6 ± 3.7 | 87.9 ± 2.0 | 87.4 ± 2.5 |
| W2 reroutes per run | 0 | 1.8 | 1.9 | 1.5 | 1.8 |

Paired vs Hedera-style, goodput mean (Mbit/s): W1 formula -1.07 [-2.81,
0.68], ML +1.07 [-1.58, 3.73], cooldown +0.77 [-0.93, 2.46]; W2 formula +0.50
[-0.96, 1.96], ML +0.02 [-1.27, 1.30], cooldown -0.78 [-2.39, 0.82].
Damage bytes were not measured live (no matched replays); predicted damage of
executed moves (cost-aware only) 16-21 MB per run in W1, 4-5 MB in W2.

Earlier: Chunk 7a found damage only for fast -> slow moves onto an EMPTY path
with a 1 -> 50 ms gap (19-77 % of the link over 10 s); Chunk 6: no damage
model beats the mean, cost-aware matches Hedera-style at 10 Mbit/s.

## Next

The cost-aware idea has now failed to beat Hedera-style in the one regime
where reroute damage is real. Options: (a) write this up as the negative
result it is (damage exists, but is too rare / too small against the gain of
fixing a collision to change goodput); (b) matched replays of these
campaigns' reroutes to measure damage per controller (cannot reuse the ECMP
hash: boot a4dff7ba is gone); (c) move to the fat-tree / AI-training traffic
(Stage 3 plan).

## Open questions for Mutahar

1. Independent recomputation of the Chunk 7b tables by a separate agent
   (the project's usual check) before the numbers go into a report?
2. Which of the next steps above (write-up, damage replays, Stage 3)?
3. Merge claude/chunk7b-compare (and claude/chunk7-regime, ~3 GB of traces)?
