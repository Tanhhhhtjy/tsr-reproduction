#!/bin/bash
set -eu -o pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
umask 077
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/test_cpu.py
/mnt/ultrarag_env/bin/python -IBu src/strict.py
