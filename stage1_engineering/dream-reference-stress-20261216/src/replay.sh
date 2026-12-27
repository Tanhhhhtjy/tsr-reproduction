#!/usr/bin/env bash
set -eu -o pipefail
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES="" TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
test -s checks/independent.json
py=../judge-stage1-20261119/rebuild/env/bin/python
for code in validate tests evaluate recalculate;do "$py" -IB src/"$code".py;done
