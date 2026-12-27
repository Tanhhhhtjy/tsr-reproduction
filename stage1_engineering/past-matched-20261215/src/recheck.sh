#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
python3 -IB src/checkpack.py
python3 -IB src/test_metrics.py
python3 -IB src/measure.py
python3 -IB src/score_split.py join
python3 -IB src/independent.py
python3 -IB src/unrated.py
python3 -IB src/report_check.py
python3 -IB census/src/gate_receipts.py
python3 -IB census/src/analyze.py
python3 -IB census/src/independent.py
python3 -IB census/src/tables.py
python3 -IB census/src/limits.py
python3 -IB census/src/confidence.py
python3 -IB standalone/src/reveal.py
python3 -IB standalone/src/independent.py
python3 -IB standalone/src/diagnosis.py
python3 -IB standalone/src/supply.py
python3 -IB origin/src/join.py
python3 -IB origin/src/independent.py
python3 -IB origin/src/overlap.py
python3 -IB src/rollup.py
python3 -IB src/next_inventory.py
