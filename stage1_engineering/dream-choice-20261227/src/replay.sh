#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES='' PIP_NO_INDEX=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
PY=../judge-stage1-20261119/rebuild/env/bin/python
test -s checks/choice-end.json
printf '534274e5b67cbf8d950ab1ad659a8c39356a3e047ade8a4a05054c5157eb1ece  protocol.json\n'|sha256sum --check --quiet
for f in tests postseal diagnostic check_decisions sensitivity check_extra;do "$PY" -IBu "src/$f.py"; done
if test -s SHA256SUMS;then sha256sum --check --quiet SHA256SUMS;fi
"$PY" -IBu src/card.py
if test -s checks/ui.json; then "$PY" -IBu src/finalize.py;fi
if test -s SHA256SUMS;then sha256sum --check --quiet SHA256SUMS;fi
