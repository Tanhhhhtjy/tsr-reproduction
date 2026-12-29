#!/bin/bash
# One evaluation only. Never acquires a lease while the paired-job controller is running.
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES='' NVIDIA_VISIBLE_DEVICES=none AGENTIC_GPU_APPROVED='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
cd "$(realpath "$(dirname "$0")/..")"
test "$#" = 2 && test "$2" = 1060896
test ! -e run/segments/06/devices/granted.json
py="$(realpath ../../../judge-stage1-20261119/rebuild/env/bin)/python"
echo "$(date -Is) waiting for predecessor to release v4r relay.lock (CPU only)"
flock -w 5700 -x analysis/relay.lock /bin/true
echo "$(date -Is) predecessor released, checking signed endpoint and handoff"
test -f run/segments/05/lease-final.json
test -f run/evaluation/access.json
test -f run/evaluation/seals/first-input.json
test ! -e run/segments/06/devices/granted.json
"$py" -IBu analysis/test_transport.py | cmp - analysis/socket-tests.json
exec "$py" -IBu analysis/measurement_socket.py "$1" "$2"
