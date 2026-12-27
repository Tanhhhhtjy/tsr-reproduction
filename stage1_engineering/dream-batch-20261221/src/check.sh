#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
  check) sequence=(seal);;
  verify) sequence=(verify visual seal);;
  all) sequence=(bind global_loss local split verify visual seal);;
  *) echo "Usage: bash src/check.sh [check|verify|all]" >&2; exit 2;;
esac
for s in "${sequence[@]}"; do "$py" -IBu "src/$s.py"; done
if [ -f SHA256SUMS ]; then sha256sum --quiet -c SHA256SUMS; fi
