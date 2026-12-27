#!/bin/bash
set -euo pipefail
cd "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
while [[ ! -f witness-results.json || ! -f checks/negative-results.json ]]; do
  if python3 -Bc 'import json; import sys; sys.exit(not any(x.get("exit_code") not in (None,0) for x in json.load(open("resource-ledger.json"))))'; then exit 2; fi
  sleep 4
done
runner=../../judge-stage1-20261119/rebuild/env/bin/python
"$runner" -B src/verify.py
"$runner" -B src/report.py
"$runner" -B src/finalize.py
