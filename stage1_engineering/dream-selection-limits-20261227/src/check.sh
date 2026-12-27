#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MKL_NUM_THREADS=1
PY=../judge-stage1-20261119/rebuild/env/bin/python
for f in bounds examples verify view; do
 "$PY" -IBu src/$f.py
done
if command -v node >/dev/null; then node src/test-ui.js; fi
if test -f SHA256SUMS ; then sha256sum -c --quiet SHA256SUMS;fi
