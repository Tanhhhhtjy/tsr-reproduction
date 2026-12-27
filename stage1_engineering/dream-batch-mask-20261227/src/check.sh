#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/.."
umask 077
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=../judge-stage1-20261119/rebuild/env/bin/python
if test -f SHA256SUMS; then sha256sum --check --quiet SHA256SUMS;fi
for f in inputs layout actual effect joint audit example summary;do "$PY" -IBu src/"$f".py; done
if test -f SHA256SUMS; then sha256sum --check --quiet SHA256SUMS;fi
