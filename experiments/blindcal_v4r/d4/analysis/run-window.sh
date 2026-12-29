#!/bin/bash
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES='' NVIDIA_VISIBLE_DEVICES=none OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
d=$(realpath "$(dirname "$0")/.."); cd "$d"
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
m="$1"; segment="$2"
test -f analysis/preflight.json
mkdir -p "logs/segments"
exec 7>"logs/segments/controller-$segment.lock"; flock -n 7
stamp=$(date +%s%N)
dest="logs/segments/$m-$segment-$stamp"
echo "$(date -Is) $py -IBu analysis/window.py $m $segment" > "$dest.command"
status=0
"$py" -IBu analysis/window.py "$m" "$segment" >"$dest.log" 2>&1 || status=$?
printf 'exit=%s\nclock=%s\n' "$status" "$(date -Is)" >"$dest.rc"
if test "$m" = d4 && test -f seals/blind.json && test -f lease-final.json; then
  "$py" -IBu src/verify.py > "logs/replay-cpu.log" 2>&1
  if test "$status" = 0 && test -f analysis/dispatch-ready; then
    "$py" -IBu analysis/finalize.py > "logs/rollup.log" 2>&1
    "$py" -IBu analysis/check_delivery.py > "logs/summary-verification.log" 2>&1
  fi
fi
exit "$status"
