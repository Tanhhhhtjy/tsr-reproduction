#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f checks/independent.json
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
sha256sum --quiet -c checks/fixture-patch.sha256
for n in test_freeze validate scores measure independent explain;do "$py" -IB src/"$n".py;done
