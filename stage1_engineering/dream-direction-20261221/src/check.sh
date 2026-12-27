#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"/..
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
for part in signals direction rank verify seal;do "$py" -IBu src/"$part".py;done
if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi
