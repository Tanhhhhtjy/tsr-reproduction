#!/usr/bin/env bash
# Local CPU verification on the existing checkout only. No writes to any upstream project.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py="../judge-stage1-20261119/rebuild/env/bin/python"
sha256sum --quiet -c SHA256SUMS
run_peer_analysis() {
  local stage="$1"
  shift
  printf 'CPU   %s\n' "$stage"
  "$py" -IBu "src/$stage.py" "$@"
}
for s in mark join summary attribution order check_new cues cues_audit; do run_peer_analysis "$s"; done
run_peer_analysis reasons count
run_peer_analysis trace count
run_peer_analysis check_accounting
run_peer_analysis mix
run_peer_analysis enumerate_mix
run_peer_analysis hash_sensitivity
run_peer_analysis issues count
run_peer_analysis feasibility
run_peer_analysis contrast count
run_peer_analysis local_bind bind
run_peer_analysis local
run_peer_analysis verify_local
run_peer_analysis release
sha256sum --quiet -c SHA256SUMS
printf 'CPU replay matched.\n'
