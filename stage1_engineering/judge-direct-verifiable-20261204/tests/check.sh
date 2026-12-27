#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=../judge-stage1-20261119/rebuild/env/bin/python
# Heavy asset rehash defaults to read-only comparison. No imports from a data directory.
"$p" -IB ../judge-joint-cal-20261203/tests/check_assets.py | cmp - checks/inherited-assets.json
"$p" -IB src/build.py
for job in data surface bindings power rules; do "$p" -IB "tests/$job.py"; done
"$p" -IB src/make_protocol.py --check
"$p" -IB tests/verify.py
