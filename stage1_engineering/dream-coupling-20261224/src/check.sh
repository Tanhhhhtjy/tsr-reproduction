#!/bin/bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -f SHA256SUMS
sha256sum --quiet -c SHA256SUMS
case "${1:-check}" in
  check) "$py" -IBu -c 'import json,hashlib,pathlib; f=pathlib.Path; a=json.loads(f("checks/independent.json").read_bytes());assert a["ok"] and a["topics"]==459 and a["summary"]==hashlib.sha256(f("summary.json").read_bytes()).hexdigest();print("PASS",a["states"])';;
  replay) "$py" -IBu src/solve.py >/dev/null
    "$py" -IBu src/verify.py;sha256sum --quiet -c SHA256SUMS;;
  *) echo "use check or replay" >&2;exit 2;;
esac
