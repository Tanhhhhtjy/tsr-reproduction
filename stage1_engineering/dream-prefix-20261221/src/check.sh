#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
 check) modules=(seal);;
 replay) modules=(tokens replay verify fixtures stats practical view seal);;
 *) exit 2;;
esac
for x in "${modules[@]}"; do "$py" -IBu src/"$x".py; done
