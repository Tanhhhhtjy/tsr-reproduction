#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
for a in tests compare recount ladder; do "$py" -IBu src/"$a".py; done
