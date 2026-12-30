#!/bin/bash
set -euo pipefail
test -z "$CUDA_VISIBLE_DEVICES"
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v5")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"
run(){ echo "$(date -Is) $*"; "$py" -IBu "$@"; }
if [[ ! -f protocol.json ]]; then
  for stage in d5 cache train measure; do run src/lease.py dry "$stage"; done
fi
run src/test_ledger.py
run src/test_socket.py
run "$j"/src/test_v5.py
run "$j"/src/test_contract.py
run "$j"/src/check_panels.py
run -c 'import sys;sys.path.insert(0,sys.argv[1]);import cache3;cache3.start(dry=True)' "$j"/src
run "$j"/src/freeze.py check
