#!/usr/bin/env bash
# Chunk 8 (LOG.md 2026-11-30 pre-registration): k=4 fat-tree, 100 Mbit/s,
# core delays 1/1/20/50 ms, cubic, RACK on, rootless. Resumable (runs with a
# run_summary.json are skipped).
#
#   scripts/chunk8_campaign.sh dataset   # 40 matched move/stay trials (80 runs)
#   scripts/chunk8_campaign.sh models    # dataset.csv + models -> models/chunk8
#   scripts/chunk8_campaign.sh w1        # 5 controllers x 10 seeds, ring8
#   scripts/chunk8_campaign.sh w2        # 5 controllers x 10 seeds, ring8_degrade
set -euo pipefail
cd "$(dirname "$0")/.."
SYS=net.ipv4.tcp_congestion_control=cubic,net.ipv4.tcp_recovery=1
DS=results/ftdata/ftdata-2026-11-30
CTRLS=ecmp,hedera,cooldown,costaware_formula,costaware_ml
INH="systemd-inhibit --what=sleep:idle:handle-lid-switch --who=sdn-reroute --why=chunk8"
case "${1:-}" in
  dataset)
    [ -f $DS/jobs.json ] || python3 experiments/ft_design.py --trials 40 --seed 88 --out $DS/jobs.json
    $INH python3 experiments/ftrunner.py replay --spec $DS/jobs.json --mbps 100 --queue 200 \
      --sysctl $SYS --out $DS ;;
  models)
    .venv/bin/python analysis/ft_dataset.py --design $DS --out $DS/dataset
    .venv/bin/python analysis/damage_model.py --data $DS/dataset/dataset.csv --target cost_round_bytes \
      --formula-gain --out results/model/model8-2026-11-30 --models models/chunk8 --group group --fig
    .venv/bin/python analysis/ft_topology_split.py --ls results/dataset/dataset7b-2026-11-14/dataset/dataset.csv \
      --ft $DS/dataset/dataset.csv --out results/model/model8-2026-11-30/topology_split ;;
  w1|w2)
    sc=ring8; [ "$1" = w2 ] && sc=ring8_degrade
    $INH python3 experiments/ftrunner.py campaign --controllers $CTRLS --scenario $sc --runs 10 \
      --seed 1 --mbps 100 --queue 200 --sysctl $SYS --cost-models models/chunk8 \
      --out results/ft/$1-$sc ;;
  *) echo "usage: $0 dataset|models|w1|w2" >&2; exit 2 ;;
esac
