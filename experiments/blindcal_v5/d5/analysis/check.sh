#!/bin/bash
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES='' NVIDIA_VISIBLE_DEVICES=void OMP_NUM_THREADS=1 BLIS_NUM_THREADS=1 RAYON_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v5")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"
for sh in analysis/*.sh "$j"/analysis/*.sh; do bash -n "$sh"; done
"$py" -IBu analysis/check_freeze.py
"$py" -IBu analysis/check_delivery.py --static
"$py" -IBu analysis/test_stop.py
"$py" -IBu "$j"/analysis/test_relay.py
"$py" -IBu src/test_socket.py
"$py" -IBu src/test_ledger.py
