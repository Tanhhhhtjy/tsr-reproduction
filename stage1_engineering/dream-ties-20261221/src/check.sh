#!/usr/bin/env bash
# No evaluation, inference or accelerator access here.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
py=../judge-stage1-20261119/rebuild/env/bin/python
case "${1:-check}" in
  archive) parts=(verify_bounds verify_reserve order verify_disputes visual test_analysis);;
  verify) parts=(verify_bounds verify_reserve order verify_disputes visual test_analysis independent verify_length verify_choice choice_view verify_match seal);;
  stats) parts=(bounds verify_bounds reserve verify_reserve order disputes verify_disputes visual test_analysis analyze independent length rounding verify_length choice verify_choice choice_view match verify_match seal);;
  check) parts=(seal);;
  *) echo "Usage: bash src/check.sh check|archive|verify|stats" >&2;exit 2;;
esac
for name in "${parts[@]}"; do "$py" -IBu src/"$name".py; done
