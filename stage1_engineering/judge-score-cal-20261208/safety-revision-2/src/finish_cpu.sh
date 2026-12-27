#!/bin/bash
# Consume only completed, authenticated blind votes. No inference or research entry point.
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
python3 -B src/readiness.py
python3 -B src/finalize.py
python3 -B src/final_multiround.py r2
python3 -B src/final_multiround.py r3
python3 -B src/final_multiround.py r4
python3 -B src/interval_diagnostics.py 4
bash src/check.sh
python3 -B src/census_diagnostics.py
python3 -B src/public_ceiling.py
python3 -B src/summarize_final.py r4
python3 -B src/progress.py
python3 -B src/package_index.py
