#!/usr/bin/env bash
# Replay numeric evidence only. Never import model code or use a GPU.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if [ "$#" -eq 0 ]; then kind=check; else kind="$1"; fi
case "$kind" in
check) series=(seal);;
verify) series=(replay_order verify_contrasts verify_prior verify_tail verify_lengths verify_links verify_explicit figure seal);;
all) series=(schedule comparisons contrast before replay_order verify_contrasts round_zero shared_order shared verify_prior tail verify_tail length_bound verify_lengths link verify_links explicit verify_explicit figure seal);;
*) echo 'Usage: bash src/check.sh [check | verify | all]' >&2;exit 2;;
esac
for stage in "${series[@]}"; do "$py" -IBu "src/$stage.py"; done
if [ -f SHA256SUMS ]; then sha256sum --quiet -c SHA256SUMS; fi
