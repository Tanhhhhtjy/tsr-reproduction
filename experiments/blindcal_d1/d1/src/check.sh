#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export OMP_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
umask 077
cd "$(dirname "$0")"
home="$(cd .. && pwd -P)"
py="$home/../../judge-stage1-20261119/rebuild/env/bin/python"
if test -e "$home/freeze.json"; then
    "$py" -IB -c 'import sys;sys.path.insert(0,".");from base import *; verify_pin();print("frozen files unchanged",pin())'
    exit 0
fi
mkdir -p ../{logs,devices,checks,inputs,raw,work,seals,signals,private,records,review,tables,training}
test -f ../checks/assets.json || cp ../..//d0/checks/assets.json ../checks/assets.json
test -f ../private/denied-canary || printf "%s\n" "CPU only sentinel" >../private/denied-canary
test -f ../checks/human-bank.json || "$py" -IBu human_bank.py
test -f ../checks/program-splits.json || "$py" -IBu split.py
test -f ../checks/people.json || "$py" -IBu people.py
test -f ../checks/first.json || "$py" -IBu jobs.py
"$py" -IBu tests.py
"$py" -IBu chain_cpu.py
"$py" -IBu objective_cpu.py
"$py" -IBu pipes.py
