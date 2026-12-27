#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if test -e SHA256SUMS;then sha256sum --check --quiet SHA256SUMS;fi
"$py" -IB src/run.py >/dev/null
"$py" -IB src/matched.py >/dev/null
"$py" -IB src/verify.py
"$py" -IB src/fixed.py >/dev/null
"$py" -IB src/assess.py checks/old-scores.json 6a473c77356cb2d4f049bbd7e48e4a75131f632ae4e3f4564ddf31c978b887c5 |cmp - checks/baseline.json
"$py" -IB src/diagnostic_check.py
"$py" -IB src/card.py
"$py" -IB src/readback.py
if test -e SHA256SUMS;then sha256sum --check --quiet SHA256SUMS;fi
