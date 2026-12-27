import json,datetime,os
from pathlib import Path
r=Path(__file__).resolve().parents[1]
os.umask(0o077)
d={x.parent.name:len(json.loads(x.read_bytes())) for x in (r/'review').glob('*/progress.json')}
done=[x.parent.name for x in (r/'review').glob('*/receipt.json')]
state='SEALED' if len(done)==12 else 'REVIEWING'
if (r/'checks/recomputed.json').exists():state='VERIFIED'
if (r/'REPORT.md').exists() and state=='VERIFIED':state='COMPLETE'
z=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),n=sum(d.values()),target=658,counts=d,sealed=sorted(done),stage=state,training=0,gpu_seconds=0,api=0)
(r/'progress.json').write_text(json.dumps(z,indent=1)+'\n')
with (r/'logs/progress.jsonl').open('a') as f:print(json.dumps(z),file=f)
print(z)

