#!/bin/bash
# Static Fit package. Never touches a CUDA context, a model shard, or an evaluation panel.
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES='' NVIDIA_VISIBLE_DEVICES=none PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 RAYON_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
cd "$(dirname "$0")"
root="$(cd .. && pwd -P)"
python="$root/../../judge-stage1-20261119/rebuild/env/bin/python"
case "${1:-}" in
  --prepare) "$python" -IBu manifest.py --prepare ;;
  --replay)
     "$python" -IBu manifest.py
     for script in fit_people recount check_truth neighbors check_streams check_gradient check_assembly check_panels check_episode check_archive check_receipts
     do
       printf 'CPU verification %s\n' "$script"
       "$python" -IBu "$script.py"
     done ;;
  '') : ;;
  *) echo 'Usage: check.sh [--prepare|--replay]' >&2; exit 64 ;;
esac
"$python" -IBu manifest.py
