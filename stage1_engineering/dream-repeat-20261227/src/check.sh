#!/bin/bash
set -eu -o pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PIP_NO_INDEX=1
if test -f SHA256SUMS;then sha256sum -c --quiet SHA256SUMS; fi
for f in tables check sensitivity pressure_check test;do ../judge-stage1-20261119/rebuild/env/bin/python -IBu "src/$f.py";done
if test -f SHA256SUMS;then sha256sum -c --quiet SHA256SUMS; fi
