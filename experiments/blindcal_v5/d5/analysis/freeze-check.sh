#!/bin/bash
set -eu -o pipefail
test -z "$CUDA_VISIBLE_DEVICES"; test "$OMP_NUM_THREADS" = 1
d=$(realpath "$(dirname "$0")/.."); j=$(realpath "$d/../fit/v5")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"; run(){ echo "$(date -Is) $*"; "$py" -IBu "$@"; }
test ! -f "$d/protocol.json"
run "$j/src/freeze.py" first
run "$j/src/freeze.py" final
run analysis/check_freeze.py
