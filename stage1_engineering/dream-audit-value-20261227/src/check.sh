#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"/..
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PIP_NO_INDEX=1 HF_HUB_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if test -f SHA256SUMS; then sha256sum --quiet -c SHA256SUMS; fi
for i in assess verify test; do nice -n 15 "$py" -IBu "src/$i.py"; done
if test -f SHA256SUMS; then sha256sum --quiet -c SHA256SUMS; fi
