#!/usr/bin/env bash
# Only re-evaluate local recorded inputs. Does not invoke drive, a model, or any external API.
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -e checks/independent.json
sha256sum --quiet -c checks/runtime.sha256
sha256sum --quiet -c checks/robustness-pin.sha256
sha256sum --quiet -c checks/text-control.sha256
"$py" -IB src/unit.py
"$py" -IB src/endpoints_test.py
"$py" -IB src/verify_inputs.py
"$py" -IB src/preflight.py
"$py" -IB src/check_raw.py scratch scratchF verify verifyF
for k in candidate scratch proof; do
  if [[ -e checks/$k-pack.json ]]; then "$py" -IB src/check_ballots.py "$k"; fi
done
"$py" -IB src/json_replay.py measure
"$py" -IB src/json_replay.py robust
"$py" -IB src/json_replay.py lex_control
"$py" -IB src/json_replay.py overlap_audit
"$py" -IB src/verify_result.py
"$py" -IB src/resource_check.py
sha256sum --quiet -c checks/instrument.sha256
"$py" -IB src/json_replay.py instrument
sha256sum --quiet -c checks/postprocessing.sha256
"$py" -IB src/final_safety.py check
"$py" -IB src/panel.py
sha256sum --quiet -c checks/order-scope.sha256
sha256sum --quiet -c checks/order-scope-extra.sha256
"$py" -IB src/order_audit.py
sha256sum --quiet -c checks/first-line.sha256
"$py" -IB src/first_line.py
"$py" -IB src/aggregate_check.py
