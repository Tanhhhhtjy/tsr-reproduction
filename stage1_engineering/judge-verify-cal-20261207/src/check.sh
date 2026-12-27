#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
py="$here/../../judge-stage1-20261119/rebuild/env/bin/python"
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
"$py" -B "$here/program_data.py"
"$py" -B "$here/layout_proof.py"
"$py" -B "$here/filter_tests.py"
"$py" -B "$here/open_anchors.py"
"$py" -B "$here/power.py"
"$py" -B "$here/archive.py"
"$py" -B "$here/cost.py"
"$py" -B "$here/protocol.py"
"$py" -B "$here/test_static.py"
