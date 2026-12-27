#!/usr/bin/env bash
set -euo pipefail
s=$(cd -- "$(dirname -- "$0")" && pwd)
py="$s/../../judge-stage1-20261119/rebuild/env/bin/python"
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$s/../checks"
{
  "$py" -B "$s/estimates.py"
  "$py" -B "$s/witnesses.py"
  "$py" -B "$s/pool_structure.py"
  "$py" -B "$s/protocol.py"
  "$py" -B "$s/test_static.py"
} 2>&1 | tee "$s/../checks/static.log"
