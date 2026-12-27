"""Check two real old-S300 rows against the complete archived PR #1 pairing CLI."""
import json
import subprocess
import sys
from assets import HERE, DEV_DATA, SNAP, NAMES, qa_rows, dev_ids, sha
from replay import canonical_row,legal_row,write_once

root=HERE/'dev'/ 'pairing_reference'
root.mkdir(exist_ok=True)
tokens=[json.loads(p.read_bytes()) for p in sorted((HERE/'dev').glob('tokens-*.json'))]
ids=sorted(d['row'] for d in tokens)
if len(ids)!=2 or not set(ids)<=dev_ids()[0]:raise ValueError('dev rows required')
sets=[]
for n in NAMES:
    raw=json.loads((DEV_DATA/f'1_{n}_judgement.json').read_bytes())
    small=[raw[i] for i in ids];sets.append(small)
    write_once(root/(n+'.json'),small)
q=qa_rows()
rows=[legal_row(i,q[i],*(g[j] for g in sets)) for j,i in enumerate(ids)]
cmd=[sys.executable,'-B',str(SNAP/'build_pairs.py'),'future','--chosen',str(root/'chosen.json'),
     '--rejected',str(root/'rejected.json'),'--future',str(root/'future.json'),'--out',str(root/'d2'),
     '--filter','--rej_tie','mi','--different-text','--max-chosen-characters','2500','--drop-invalid-scores']
print('official source argv',cmd,flush=True)
subprocess.run(cmd,check=True)
path=root/'d2/train.json'
expected=''.join(json.dumps(canonical_row(r),ensure_ascii=False)+'\n' for r in rows).encode()
if path.read_bytes()!=expected:raise ValueError('D2 bytes differ')
print('old S300 only',ids,'D2 bytes',len(expected),'sha256',sha(path),'byte-identical Default and fixed rejected')
