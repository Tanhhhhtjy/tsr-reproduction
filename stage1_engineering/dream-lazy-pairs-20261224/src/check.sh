#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
umask 077
py=../judge-stage1-20261119/rebuild/env/bin/python
sha256sum --quiet -c SHA256SUMS
run() { "$py" -IBu "src/$1.py"; }
case "${1:---integrity}" in
 --from-archive) run replay; run load_audit; run duplicate; run necessity;;
 --verify-proof) ;;
 --integrity) run summarize; echo 'Manifest and cross-totals verified.'; exit 0;;
 *) echo 'Expected --integrity, --verify-proof or --from-archive' >&2; exit 2;;
esac
run fixtures
run certify
run check_batch
run check_necessity
run summarize
sha256sum --quiet -c SHA256SUMS
echo 'PASS. Files unmodified. No generation or training.'
