#!/usr/bin/env bash
set -eu -o pipefail
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../../judge-stage1-20261119/rebuild/env/bin/python
# Preserve the ballot bindings. Do not reissue an assigned packet with new blind IDs.
for role in a b c; do test -s "votes/$role.json"; test -s "private/seed-$role"; done
python3 -B src/screen.py
"$py" -B src/reconcile.py
python3 -B src/history.py
python3 -B src/sealed_closed.py
python3 -B src/join.py
python3 -B src/seal.py
python3 -B src/prepare_revision.py
python3 -B src/test_safety.py 2>&1 | tee checks/tests.log
python3 -B src/independent.py
sha256sum protocol-revised.json
