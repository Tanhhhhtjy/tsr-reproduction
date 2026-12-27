#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=../judge-stage1-20261119/rebuild/env/bin/python
for f in graph identity_free proof verify alignment audit_extra contrast contrast_verify bundle;do "$PY" -IBu "src/$f.py";done
if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi
