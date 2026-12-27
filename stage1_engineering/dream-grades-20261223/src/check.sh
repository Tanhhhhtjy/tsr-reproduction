#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
 check) steps=(seal);;
 replay) steps=(seal bind fixtures isolate confirm limit recount paired check_duels finish seal);;
 *) exit 2;;
esac
for a in "${steps[@]}";do "$py" -IBu "src/$a.py";done
