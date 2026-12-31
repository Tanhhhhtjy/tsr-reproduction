#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py="${PYTHON:-python3}"
"$py" -IB src/verify_archive.py
"$py" -IB src/replay_stats.py
if [[ $# -gt 0 ]]; then
  "$py" -IB src/replay_pairs.py "$@"
fi
