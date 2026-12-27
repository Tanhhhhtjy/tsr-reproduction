#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"/..
umask 077
export CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if test -f SHA256SUMS; then sha256sum -c --quiet SHA256SUMS; fi
"$py" -IB src/bounds.py
"$py" -IB src/independent.py
if test -f SHA256SUMS; then sha256sum -c --quiet SHA256SUMS; fi
