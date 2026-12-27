#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
sha256sum --quiet -c SHA256SUMS
for f in order graphs hide2 seal;do nice -n 15 "$py" -IBu src/"$f".py;done
sha256sum --quiet -c SHA256SUMS
