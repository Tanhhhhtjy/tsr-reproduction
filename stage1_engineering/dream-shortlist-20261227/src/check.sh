#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum --check --quiet SHA256SUMS
for target in order cost independent resolve; do
 nice -n 15 ../judge-stage1-20261119/rebuild/env/bin/python -IBu "src/$target.py"
done
