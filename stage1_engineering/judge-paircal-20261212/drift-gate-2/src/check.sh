#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
py=../../judge-stage1-20261119/rebuild/env/bin/python
for s in choose cache audit disclosure power fixtures test_final; do
  "$py" -B "src/$s.py"
done
"$py" -B src/seal_final.py "$@"
"$py" -B - <<'PY'
import json,hashlib,pathlib
d=pathlib.Path.cwd()
root=d.parents[2]
h=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
q=json.loads((d/'protocol.json').read_text())
assert q['status']=='FROZEN' and q['launch_allowed']
assert all(h(root/k)==v for k,v in q['parent_pins'].items())
assert all(h(d/k)==v for k,v in q['supplement_pins'].items())
p=json.loads((d.parent/'protocol.json').read_text())
assert all(p[k]==q[k] for k in ('model','interface','fit','gates','routes'))
assert q['cache']['entries']==sum(1 for _ in (d/'inputs/cache-manifest.jsonl').open())==11850
assert q['parent']['sha256']==h(d.parent/'protocol.json')
print('OK immutable parent; all',len(q['parent_pins']),'parent and',len(q['supplement_pins']),'supplement bindings verified')
PY
sha256sum protocol.json inputs/{sample.json,cache-manifest.jsonl,teacher-manifest.json,live-index.json} checks/{second-revision,tests,isolation,power,old-disclosure,fragility,cost}.json

