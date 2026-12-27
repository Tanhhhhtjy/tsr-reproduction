#!/usr/bin/env bash
# Called explicitly for one pair of sequential jobs; no timers, scientific retries or scheduler.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
py=../judge-stage1-20261119/rebuild/env/bin/python
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
test "$1" = scratch || test "$1" = verify
test -f checks/"$1"-allow.json
for name in "$1" "$1"F; do
  test -s checks/"$name"-allow.json
  test ! -e "raw/$name.json"
  # Inventory is advisory. The controller independently re-verifies the lease twice before each launch.
  timeout 45s nvidia-smi --query-gpu=index,uuid,name,memory.used,utilization.gpu --format=csv >"checks/$name-devices.csv" || true
  timeout 45s nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv >"checks/$name-busy.csv" || true
  date -Iseconds
  "$py" -IBu src/drive.py "$name" >"logs/$name-driver.log" 2>&1
  CUDA_VISIBLE_DEVICES="" "$py" -IBu src/check_raw.py "$name" | tee "logs/$name-verification.log"
done
date -Iseconds

