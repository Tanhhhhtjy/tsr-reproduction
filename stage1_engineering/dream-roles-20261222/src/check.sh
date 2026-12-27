#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" TOKENIZERS_PARALLELISM=false TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
 check) steps=(seal);;
 replay) steps=(seal bind inventory recover verify budget verify_budget effort verify_effort sensitivity audit_sensitivity choice check_choice choice_sensitivity view seal);;
 *) printf '%s\n' 'Only check and replay are available.' >&2; exit 2;;
esac
for name in "${steps[@]}"; do "$py" -IBu "src/$name.py"; done
