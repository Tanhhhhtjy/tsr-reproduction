#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
py=../../judge-stage1-20261119/rebuild/env/bin/python
"$py" -B cache_audit.py
"$py" -B analyze.py
"$py" -B appendix.py
"$py" -B verify.py
