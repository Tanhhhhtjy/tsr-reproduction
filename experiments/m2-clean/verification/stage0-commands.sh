#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
cmp inputs/system.json ../m2-judge-dpo-20261231/inputs/system.json
for script in project construct inputs assets reuse;do "$py" -IBu "src/$script.py";done
bash src/check.sh
"$py" -IBu src/verify_selection.py
"$py" -IBu src/freeze.py
"$py" -IBu src/audit_locked.py b30e9335d63d98745e6bd7a96b43e6f0d32cb447bdd67cf1467b127c950b8327
