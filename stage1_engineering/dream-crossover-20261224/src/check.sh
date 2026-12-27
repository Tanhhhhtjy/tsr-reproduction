#!/bin/bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
  check)
    test -f SHA256SUMS
    sha256sum --quiet -c SHA256SUMS
    "$py" -IBu src/finish.py ;;
  replay)
    test -f checks/crossover-end.json
    if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi
    for prog in analyze independent limits verify_limits view finish;do "$py" -IBu "src/$prog.py";done
    if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi ;;
  *) echo "use check or replay" >&2;exit 2 ;;
esac
