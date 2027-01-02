#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --check --quiet SHA256SUMS
exec "${PYTHON:-python3}" -IBu src/verify_archive.py
