#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
trap 'echo "$?" >logs/controller-p1.exit' EXIT
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/drive_p1.py read
"$py" -IBu src/scores.py
"$py" -IBu src/measure.py
