#!/bin/bash
# One foreground run only, no network, no scheduling, no GPU. Refuse a second pass.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
umask 077
test ! -e checks/signal-end.json
test ! -e SHA256SUMS
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -f checks/sha-assets.json
if test ! -e freeze.json;then "$py" -IBu src/freeze.py;fi
"$py" -IBu src/run.py signal
"$py" -IBu src/analysis.py
