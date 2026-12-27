#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
sha256sum --quiet -c SHA256SUMS
run(){ "$py" -IBu "src/$1.py"; }
case "${1:---integrity}" in
 --integrity) ;;
 --verify|--reconstruct)
    run reuse
    run bind
    if [[ "$1" == "--reconstruct" ]]; then run construct; fi
    run results
    run verify
    run stress
    run paired
    ;;
 *) echo 'Expected --integrity, --verify or --reconstruct' >&2; exit 2;;
esac
run summary
run view
run audit
sha256sum --quiet -c SHA256SUMS
echo 'PASS. No model calls or new ballots. Files unmodified.'
