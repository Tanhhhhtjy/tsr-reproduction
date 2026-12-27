#!/usr/bin/env bash
# Offline CPU-only checks. Requires complete sealed review receipts.
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HOME="$PWD/work/hf_home" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=../judge-stage1-20261119/rebuild/env/bin/python
for z in notes answers; do "$p" -IB src/check_raw.py "$z"; done
"$p" -IB src/check_cap.py
for s in src/test_stats.py cap/src/seal_cap.py src/measure.py src/verify.py src/explain.py src/within.py src/tables.py; do "$p" -IB "$s"; done
