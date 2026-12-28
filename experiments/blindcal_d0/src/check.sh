#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
umask 077
cd "$(dirname "$0")"
path="$(pwd -P)"
home="$(cd "$path"/.. && pwd -P)"
py="$home/../../judge-stage1-20261119/rebuild/env/bin/python"
test -x "$py"
if test -e "$home/freeze.json"; then
    # Prevent a rerun from mutating a single frozen input, receipt, rank or label.
    "$py" -IB -c 'import sys;sys.path.insert(0,".");from base import *; verify_pin();print("frozen files unchanged",pin())'
    exit 0
fi
mkdir -p ../{logs,devices,checks,inputs,raw,work,seals,signals,private,records,review,tables}
test -f ../checks/assets.json || "$py" -IBu assets.py
test -f ../private/open-screen.json || "$py" -IBu human.py
printf '%s\n' 'CPU isolation sentinel, contains no data' > ../private/denied-canary
"$py" -IBu build.py
"$py" -IBu jobs.py
"$py" -IBu tests.py
"$py" -IBu invariants.py
"$py" -IBu pipes.py
