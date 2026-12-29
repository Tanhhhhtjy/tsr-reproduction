#!/bin/bash
# Run only after the immutable live post-decision receipt is present. No inference, no original panel reopen.
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES='' NVIDIA_VISIBLE_DEVICES=none OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
cd "$(realpath "$(dirname "$0")/..")"
py="$(realpath ../../../judge-stage1-20261119/rebuild/env/bin)/python"
test -f run/segments/06/lease-final.json
test -f run/evaluation/decision.json
test -f run/evaluation/authorized-join.json
"$py" -IBu - <<'PY'
from pathlib import Path
import json
d=json.loads(Path('run/evaluation/decision.json').read_bytes())
assert d['complete'] and d['independent']['official_vs_frozen']=='agree' and d['monitor']['verified']
assert json.loads(Path('run/segments/06/lease-final.json').read_bytes())['full_handoff_check']
PY
"$py" -IBu analysis/test_transport.py | cmp - analysis/socket-tests.json
"$py" -IBu analysis/test_relay.py | cmp - analysis/continuation-check.json
"$py" -IBu analysis/train_chain.py
"$py" -IBu analysis/fit_descriptives.py
"$py" -IBu analysis/reference_consistency.py
"$py" -IBu analysis/variant_readback.py
"$py" -IBu analysis/summary.py
"$py" -IBu analysis/check_fit.py
"$py" -IBu analysis/gatecard.py
