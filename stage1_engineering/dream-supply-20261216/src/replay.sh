#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -f checks/independent.json
sha256sum --quiet -c checks/accounting.sha256
sha256sum --quiet -c checks/supplemental-analyses.sha256
"$py" -IB src/count.py
"$py" -IB src/coverage.py
"$py" -IB src/json_replay.py merge
"$py" -IB src/recount.py
sha256sum --quiet -c checks/availability.sha256
"$py" -IB src/json_replay.py availability
sha256sum --quiet -c checks/selection.sha256
sha256sum --quiet -c checks/replay-extra.sha256
"$py" -IB src/json_replay.py selection
sha256sum --quiet -c checks/bridge.sha256
"$py" -IB src/bridge.py
"$py" -IB src/reliability.py
"$py" -IB src/view.py
