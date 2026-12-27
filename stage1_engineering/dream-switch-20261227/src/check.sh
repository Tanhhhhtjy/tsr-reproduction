#!/bin/bash
# Strictly offline. Intentionally no worker invocation.
set -euo pipefail
cd "$(dirname "$0")/.."
export RAYON_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES="" MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
test -s raw/closed.json
test -s summary.json
test -s checks/independent.json
for job in fixtures report_values recompute receipt channels audit_channels numbers;do
 nice -n 15 ../judge-stage1-20261119/rebuild/env/bin/python -IBu "src/$job.py"
done
