#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1
py=/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/env/bin/python
for p in closed closed_check witnesses panels decision verify pool_check seal attest; do
    "$py" -B "src/$p.py"
    echo "PASS $p"
done
