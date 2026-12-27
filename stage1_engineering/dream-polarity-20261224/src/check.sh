#!/bin/bash
# CPU readback only. Never call run.py, layout.py or freeze.py through the replay path.
set -eu -o pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
  check) test -f SHA256SUMS;sha256sum --quiet -c SHA256SUMS; "$py" -IBu src/check_receipts.py;;
  replay) if [ -f SHA256SUMS ];then sha256sum --quiet -c SHA256SUMS;fi
    for m in preflight structure bridge verify_bridge analyze verify geometry view finish check_receipts;do "$py" -IBu "src/$m.py";done
    if [ -f SHA256SUMS ];then sha256sum --quiet -c SHA256SUMS;fi;;
  *) echo 'use check or replay' >&2;exit 2;;
esac
