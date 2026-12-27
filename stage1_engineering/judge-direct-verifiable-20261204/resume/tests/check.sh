#!/usr/bin/env bash
set -euo pipefail
bundle="$(cd "$(dirname "$0")/.." && pwd)"
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$bundle/../../judge-stage1-20261119/rebuild/env/bin/python" -IB "$bundle/tests/check.py"
