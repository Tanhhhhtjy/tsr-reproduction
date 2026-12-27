#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
python3 -B src/test_v2.py
python3 -B src/test_round2.py
python3 -B src/test_extensions.py
python3 -B src/verify.py
round=$(python3 -B -c "import json;print(json.load(open('checks/review-chain.json'))['final_round'])")
python3 -B src/verify_multi.py "$round"
python3 -B src/final_tests.py "$round"
