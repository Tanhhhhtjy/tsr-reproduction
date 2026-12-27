#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
for n in prepare validate freeze measure independent controls review_control stop_token prefix visible;do "$py" -IBu src/"$n".py;done
