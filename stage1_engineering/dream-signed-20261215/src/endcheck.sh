#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" HF_HOME="$PWD/work/hf_home" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
py=../judge-stage1-20261119/rebuild/env/bin/python
date -Iseconds
sha256sum --quiet -c checks/incident2/unchanged.sha256
"$py" -IB src/measure.py
"$py" -IB src/verify.py
python3 -IB src/decompose.py
python3 -IB src/interval_audit.py
python3 -IB - <<'PY'
import json,hashlib
from pathlib import Path
d=json.load(open('summary.json'))
pin=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
for name,target in [('REPORT.md','report'),('resource-ledger.json','resource'),('checks/interval-audit.json','intervals'),('checks/availability.json','decomposition')]:
 assert pin(name)==d[target]
assert d['verified']==json.load(open('checks/verification.json'))
assert d['freeze']==json.load(open('freeze.json'))
rt=d['freeze']['runtime']
assert rt['drive.py']==pin('src/drive.py')
assert rt['worker.py']==pin('checks/incident1/original.py')
fix=json.load(open('checks/incident1/repair.json'))
assert fix['after']==pin('src/worker.py') and fix['no_generations']
assert pin('protocol.json')==d['freeze']['sha256']==fix['protocol']
for stem in d['raw_evidence']:
 assert d['raw_evidence'][stem]==pin('raw/'+stem+'.json')
 assert json.load(open('raw/'+stem+'.json'))['source']==fix['after']
print('REPORT, summary, amended runtime provenance, original outputs and protocol OK')
PY
sha256sum protocol.json summary.json REPORT.md
date -Iseconds
