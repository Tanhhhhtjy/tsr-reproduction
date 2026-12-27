#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_INDEX=1 HF_HUB_OFFLINE=1
PY=../judge-stage1-20261119/rebuild/env/bin/python
if test -s SHA256SUMS; then sha256sum --check --quiet SHA256SUMS; fi
for file in estimate pressure verify check_pressure reserve check_reserve tests card check_card; do "$PY" -IBu "src/$file.py";done
if test -s SHA256SUMS; then sha256sum --check --quiet SHA256SUMS; fi
