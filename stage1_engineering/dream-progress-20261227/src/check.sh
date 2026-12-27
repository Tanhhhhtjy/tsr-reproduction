#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
nice -n 15 ../judge-stage1-20261119/rebuild/env/bin/python -IBu src/requirements.py
nice -n 15 ../judge-stage1-20261119/rebuild/env/bin/python -IBu src/assemble.py
nodebin=$(command -v node || true)
if test -z "$nodebin"; then
 for binary in ~/.vscode-server/cli/servers/Stable-*/server/node; do
  if test -x "$binary"; then nodebin=$binary;break;fi
 done
fi
test -n "$nodebin"
"$nodebin" src/check-ui.js
nice -n 15 ../judge-stage1-20261119/rebuild/env/bin/python -IBu src/validate.py
