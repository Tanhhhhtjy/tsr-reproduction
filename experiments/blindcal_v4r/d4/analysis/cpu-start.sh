#!/bin/bash
set -euo pipefail
test -z "$CUDA_VISIBLE_DEVICES"
d=$(realpath "$(dirname "$0")/..")
j=$(realpath "$d/../fit/v4r")
py=$(realpath "$d/../../judge-stage1-20261119/rebuild/env/bin")/python
cd "$d"
run(){
 echo "$(date -Is) $*"
 "$py" -IBu "$@"
}
run src/people.py
run src/init_cpu.py
run "$j"/src/reuse.py
run "$j"/src/strata.py
