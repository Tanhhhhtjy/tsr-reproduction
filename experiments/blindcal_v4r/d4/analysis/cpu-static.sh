#!/bin/bash
set -euo pipefail
test -z "$CUDA_VISIBLE_DEVICES"
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v4r")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"
run(){ echo "$(date -Is) $*"; "$py" -IBu "$@"; }
for stage in d4 cache train measure; do run src/lease.py dry "$stage"; done
run "$j"/src/test_contract.py
run "$j"/src/check_panels.py
run -c 'import sys;sys.path.insert(0,sys.argv[1]);import cache3;cache3.start(dry=True)' "$j"/src
run "$j"/src/freeze.py check
