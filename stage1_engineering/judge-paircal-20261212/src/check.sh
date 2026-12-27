#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
mkdir -p checks inputs
{
 for code in pc panels runtime rescore planning protocol fixtures; do
   echo "CPU $code"
   "$py" -B "src/$code.py"
 done
 sha256sum protocol-draft.json checks/{static,power,cost}.json
} 2>&1 | tee checks/static.log

