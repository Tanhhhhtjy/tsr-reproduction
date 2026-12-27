#!/usr/bin/env bash
# Pure CPU. No model inference. Optional local tokenizer and private output checks.
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if (( $# > 2 )); then
    echo 'Usage: check_route_b.sh [local_tokenizer_directory [approved_experiment_root]]' >&2
    exit 2
fi
tokenizer=()
if (( $# >= 1 )); then
    tokenizer=(--tokenizer "$1")
fi
"${PYTHON:-python}" -IB "$here/test_offline.py" "${tokenizer[@]}" -v
"${PYTHON:-python}" -IB "$here/test_route_b.py" -v
if (( $# == 2 )); then
    "${PYTHON:-python}" -IB "$here/summarize_b.py" "$2" "${tokenizer[@]}"
    "${PYTHON:-python}" -IB "$here/summarize_b.py" "$2" --field u1
    "${PYTHON:-python}" -IB "$here/summarize_b.py" "$2" --field digit
fi
