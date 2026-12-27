#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" TOKENIZERS_PARALLELISM=false TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
 check) modules=(seal);;
 replay) modules=(geometry tests audit_layout anchor audit_anchor anchor_quality audit_quality ledger analyze audit_read audit_stats flip_readback length_audit audit_length remainder audit_remainder view seal);;
 *) printf '%s\n' 'Only check and replay are available.' >&2; exit 2;;
esac
for entry in "${modules[@]}";do "$py" -IBu "src/$entry.py"; done
