#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for p in match combine recount stress neighbors; do ../judge-stage1-20261119/rebuild/env/bin/python -IBu src/"$p".py; done
