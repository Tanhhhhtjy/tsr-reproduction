#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
for step in paths panel recount event validate_event tests curves;do
 ../judge-stage1-20261119/rebuild/env/bin/python -IBu "src/$step.py"
done
nodebin=$(command -v node || true)
if test -z "$nodebin"; then
 for binary in ~/.vscode-server/cli/servers/Stable-*/server/node; do
  if test -x "$binary"; then nodebin=$binary;break;fi
 done
fi
test -n "$nodebin";"$nodebin" src/test-ui.js
