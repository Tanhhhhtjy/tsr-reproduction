"""Populate and validate only the five named, manifest-pinned, inert data assets."""
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import sys

if not sys.flags.isolated: raise SystemExit('use python -I')
b=Path(__file__).resolve().parents[1]
project=b.parents[2]
archive=next((project/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('tsr-llama31-8b-cap2500-judge0-1113a'))
src=next((project/'tsr-collab-qst137-20261108/dl/x').glob('*/experiments/tsr-singlecopy-20261104-best/inputs'))
manifest=archive/'provenance/dataset-manifest.json'
allowed={'sft_data/'+n for n in ('eft_train.jsonl','ift_train.jsonl','ultrachat_test.json')} | {'SelfPlayBeginData/qa1.jsonl','SelfPlayBeginData/qa2.jsonl'}
rows=json.loads(manifest.read_bytes())
if set(x['path'] for x in rows)!=allowed:raise ValueError('unexpected filename in manifest')
results=[]
for entry in rows:
 name=entry['path']
 buf=gzip.decompress((src/(name+'.gz')).read_bytes())
 digest=hashlib.sha256(buf).hexdigest()
 if len(buf)!=entry['bytes'] or digest!=entry['sha256']:raise ValueError('digest mismatch '+name)
 try: parsed=json.loads(buf)
 except json.JSONDecodeError: parsed=[json.loads(x) for x in buf.splitlines()]
 if len(parsed)!=entry['rows']:raise ValueError('count mismatch '+name)
 dest=b/'data'/name;dest.parent.mkdir(exist_ok=True)
 if not dest.exists():dest.write_bytes(buf)
 if hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:raise ValueError('staged data changed')
 results.append(dict(file=name,rows=len(parsed),bytes=len(buf),sha256=digest,source=str(src/(name+'.gz'))))
 print(name,len(parsed),digest)
(b/'data-verification.json').write_text(json.dumps(dict(upstream_commit='020266aa9ef3cc35bf81384c9b59f98cff62aa1c',files=results),indent=2)+'\n')
