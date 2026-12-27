#!/usr/bin/env bash
# Offline readback. No drive.py, worker.py, GPU query or network.
set -euo pipefail
cd "$(dirname "$0")"/..
umask 077
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
step() {
  "$py" -IB "src/$1.py" "$2"
}
if [ -e SHA256SUMS ]
then
    sha256sum --quiet -c SHA256SUMS
fi
test -s checks/output-seal.json
step preanalysis ""
step select_outputs ""
step agreement lock
step coverage ""
step instrument ""
step measure ""
step independent ""
if "$py" -IB -c 'import json; raise SystemExit(int(not json.load(open("checks/coverage.json"))["extraction_ok"]))'
then
  step agreement score
else
  "$py" -IB -c 'import json; assert json.load(open("results.json"))["route"]=="STOP_INSTRUMENT"'
fi
step assemble ""
step view ""
if [ -e SHA256SUMS ]
then
    sha256sum --quiet -c SHA256SUMS
fi
echo 'Offline readback OK'
