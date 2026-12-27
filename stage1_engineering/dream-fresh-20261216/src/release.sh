#!/usr/bin/env bash
# Explicit CPU review checkpoints. No model start inside this script.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/check_readers.py
case "$1" in
  answers)
    "$py" -IBu src/admit.py release g0 g1 g2 g3
    "$py" -IBu src/proof.py release
    ;;
  judges)
    shift
    "$py" -IBu src/admit.py seal "$@"
    "$py" -IBu src/proof.py prequality
    ;;
  result)
    "$py" -IBu src/check_readers.py --complete
    "$py" -IBu src/test_flow.py
    "$py" -IBu src/paired.py
    "$py" -IBu src/tables.py
    "$py" -IBu src/proof.py all
    "$py" -IBu src/page.py
    ;;
  *) echo "expected answers, judges + ordered safety groups, or result"; exit 2;;
esac
