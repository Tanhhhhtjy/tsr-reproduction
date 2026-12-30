#!/bin/bash
set -euo pipefail
test -z "$CUDA_VISIBLE_DEVICES"
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v5")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"
test ! -f protocol.json
run(){
 echo "$(date -Is) $*"
 "$py" -IBu "$@"
}
run src/provision.py
run src/people.py
run src/init_cpu.py
run "$j"/src/reuse.py
run -c 'import sys;sys.path.insert(0,sys.argv[1]);import extend;extend.build()' "$j"/src
run "$j"/src/supply.py
run "$j"/src/strata.py
