#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$(dirname "$0")/.."
sha256sum --quiet -c SHA256SUMS
"${PYTHON:-python3}" -IB src/verify.py
