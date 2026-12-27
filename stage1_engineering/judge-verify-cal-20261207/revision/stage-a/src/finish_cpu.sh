#!/bin/bash
set -euo pipefail
p="$(cd "$(dirname "$0")/.." && pwd)"
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1
exe="$p/../../../judge-stage1-20261119/rebuild/env/bin/python"
for script in anchors_cpu readback analysis_a verify_metrics finish_a; do
    echo "$(date -u --iso-8601=seconds) $exe -IB $p/src/$script.py"
    "$exe" -IB "$p/src/$script.py"
    echo "$(date -u --iso-8601=seconds) $script exit=0"
done

if test -f "$p/../summary.json"; then "$exe" -IB "$p/src/report_details.py"; fi
