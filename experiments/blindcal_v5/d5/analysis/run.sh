#!/bin/bash
# Execute exactly one handed-over segment, never seek another lease on exit.
set -euo pipefail
umask 077
test -z "$CUDA_VISIBLE_DEVICES"
export CUDA_VISIBLE_DEVICES='' AGENTIC_GPU_APPROVED='' NVIDIA_VISIBLE_DEVICES=void OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 BLIS_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v5")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
test "$#" -eq 1
receipt=$(realpath "$1");test "$(dirname "$receipt")" = "$d/grants"
cd "$d"
exec 8>analysis/controller.lock; flock -n 8
run(){ echo "$(date -Is) $*"; "$py" -IBu "$@"; }
run analysis/check_freeze.py
case "$(basename "$receipt")" in
  01-d5-*.json)
    test ! -f summary.json
    run analysis/transport.py d5 1 "$receipt"
    run src/verify.py
    run analysis/finalize.py
    run analysis/check_delivery.py
    ;;
  0[2-6]-*.json)
    run "$j/analysis/relay.py" "$receipt"
    ;;
  *) exit 2;;
esac
