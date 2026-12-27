#!/bin/bash
set -eu
umask 077
here="$(cd "$(dirname "$0")/.." && pwd)"
interpreter="$(cd "$here/../../judge-stage1-20261119/rebuild/env/bin" && pwd)/python"
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
for job in reconstruct measure crosscheck finish; do
  "$interpreter" -IB "$here/src/$job.py" > "$here/logs/$job.log" 2>&1
done
