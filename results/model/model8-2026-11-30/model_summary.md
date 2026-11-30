# Damage model evaluation

Data: results/ftdata/ftdata-2026-11-30/dataset/dataset.csv (sha256 cb76f0a038dcdb10), 40 rows, 40 groups by `group`, split GroupKFold(10). Target cost_round_bytes (bytes over 10 s). MAE in kB (1 kB = 1000 bytes), mean ± 95 % CI over folds. Agreement = share of held-out rows where the rule decides as it would with the measured damage.

| target | estimator | MAE kB | pooled MAE kB | agreement |
|---|---|---|---|---|
| cost_round_bytes | mean | 24724.1 ± 8866.8 | 24724.1 | 0.62 ± 0.15 |
| cost_round_bytes | formula | 13569.5 ± 5790.5 | 13569.5 | 0.60 ± 0.15 |
| cost_round_bytes | tree | 17436.3 ± 5994.0 | 17436.3 | 0.53 ± 0.18 |
| cost_round_bytes | gbr | 14401.6 ± 5541.3 | 14401.6 | 0.60 ± 0.19 |

Decision time per flow (cost.decide_move, saved estimators):

- formula: median 0.003 ms, p99 0.004 ms (n = 500)
- gbr: median 0.177 ms, p99 0.227 ms (n = 500)
