#!/usr/bin/env bash
# Chunk 8, everything in order, detached-safe (each step is resumable):
#   setsid nohup scripts/chunk8_all.sh > results/ft/chunk8_all.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
echo "start $(date) boot $(cat /proc/sys/kernel/random/boot_id)"
scripts/chunk8_campaign.sh dataset >> results/ftdata/ftdata-2026-11-30/campaign.console.log 2>&1
echo "dataset done $(date)"
scripts/chunk8_campaign.sh models > results/ft/models.console.log 2>&1
echo "models done $(date)"
for w in w1 w2; do
  mkdir -p results/ft/campaign-$w
  scripts/chunk8_campaign.sh $w > results/ft/campaign-$w/campaign.console.log 2>&1
  echo "$w done $(date)"
done
echo "all done $(date)"
