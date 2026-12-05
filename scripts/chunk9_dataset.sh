#!/usr/bin/env bash
# Chunk 9 training data (LOG.md 2026-12-05): queue 200 (design seed 99) and
# queue 50 (seed 98), alternating blocks of 20 states, stopping at the
# deadline. Resumable (the runner skips finished runs). Detached:
#   setsid nohup systemd-inhibit --what=sleep:idle:handle-lid-switch \
#     scripts/chunk9_dataset.sh >> results/value/dataset.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
DEADLINE=$(date -d '2026-12-06 20:00 +0500' +%s)
D200=results/value/ds-q200
D50=results/value/ds-q50
[ -f $D200/design.csv ] || python3 experiments/value_design.py --states 180 --seed 99 --out $D200
[ -f $D50/design.csv ] || python3 experiments/value_design.py --states 180 --seed 98 --out $D50
echo "start $(date) boot $(cat /proc/sys/kernel/random/boot_id)"
for b in 00 01 02 03 04 05 06 07 08; do
  for d in "$D200 200" "$D50 50"; do
    set -- $d
    if [ "$(date +%s)" -ge "$DEADLINE" ]; then echo "deadline reached $(date)"; exit 0; fi
    echo "== $1 block $b $(date) power $(cat /sys/class/power_supply/A*/online)"
    python3 experiments/runner.py replay --spec $1/jobs-b$b.json --mbps 100 --queue $2 \
      --keep-pcaps none --out $1
  done
done
echo "all done $(date)"
