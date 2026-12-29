#!/bin/bash
set -eu -o pipefail
test -z "$CUDA_VISIBLE_DEVICES"; test "$OMP_NUM_THREADS" = 1
d=$(realpath "$(dirname "$0")/.."); j=$(realpath "$d/../fit/v4r")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"; run(){ echo "$(date -Is) $*"; "$py" -IBu "$@"; }
run "$j/src/freeze.py" first
run "$j/src/freeze.py" final
run analysis/continuity.py
run analysis/check_package.py
run analysis/check_handoff.py
run analysis/audit_base.py
run analysis/check_delivery.py --static
