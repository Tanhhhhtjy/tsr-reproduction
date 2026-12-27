#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -IB src/test_metrics.py
python3 -IB src/measure.py
python3 -IB src/verify.py
python3 -IB src/ledger.py
python3 -IB src/inventory.py
python3 -IB src/check_tables.py
python3 -IB options/src/join.py
python3 -IB options/src/independent.py
python3 -IB src/total.py
python3 -IB options/src/limits.py
