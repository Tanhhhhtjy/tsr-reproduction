#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if test -f SHA256SUMS;then sha256sum -c --quiet SHA256SUMS;fi
for job in issue_cross crosscheck collect design guide check_guide;do
  "$py" -IB "src/$job.py" >/dev/null
  echo "$job OK"
done
if test -f SHA256SUMS;then sha256sum -c --quiet SHA256SUMS;fi
