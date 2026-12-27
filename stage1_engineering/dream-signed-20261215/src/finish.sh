#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
py=../judge-stage1-20261119/rebuild/env/bin/python
export CUDA_VISIBLE_DEVICES="" HF_HOME="$PWD/work/hf_home" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for i in $(seq 1 200); do
    "$py" -IB src/review_progress.py
    count=$(find review -name receipt.json -type f |wc -l)
    if [ "$count" = 6 ]; then break; fi
    sleep 15
done
test "$count" = 6
"$py" -IB src/join.py
"$py" -IBu src/drive.py judge
"$py" -IB src/measure.py
"$py" -IB src/verify.py
"$py" -IB src/decompose.py
"$py" -IB src/interval_audit.py
"$py" -IB src/report.py

