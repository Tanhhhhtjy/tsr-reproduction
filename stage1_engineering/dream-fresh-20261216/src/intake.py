"""Protected OASST intake. Reads public prompts and hashes only. Does not open confirmation sets."""
from pathlib import Path
import sys,json,re,hashlib
from collections import Counter
R=Path(__file__).resolve().parents[1];E=R.parent
T=E/'judge-open-taxonomy-20261203/pilot';V=E/'judge-reference-training-20261202/v3/private/public.json'
sys.path.insert(0,str(T/'src'))
from frame import construct,Index
from common import panel,filehash,digest,read,SRC_SHA,SRC,REV
assert filehash(SRC)==SRC_SHA
audit,rows,questions=construct();assert audit['frame_sha256']==read(T/'withheld/frame-audit.json')['frame_sha256']
other=read(V);pilot=read(T/'withheld/selection.json')
exclude={x['source'] for x in other}|{x['root_id'] for x in pilot}
near=Index()
for x in other:near.add(x['question'])
for x in pilot:near.add(questions[x['source_id']])
F=E/'judge-paircal-hh-20261214/inputs/training-sha256.json'
train=set(read(F)['questions'])
prev=E/'judge-self-loop-20261214/run/private/frame.json'
for group in read(prev)['intake'].values():
 for row in group:exclude.add(row['id']);near.add(row['q'])
add={}
for file in sorted((E/'judge-stage1-20261119/rebuild/data').glob('*/*.jsonl')):
 add[file.name]=0
 for line in file.open():
  t=json.loads(line);s=t['prompt']
  if file.name=='eft_train.jsonl':
   vals=re.findall(r'(?is)(?:\bUser:|question:\s*)(.*?)(?=<response>|\n(?:Answer|Response):|\Z)',s)
   for q in vals:near.add(q)
   train.add(digest(s));continue
  near.add(s);add[file.name]+=1
extra=set()
for p in (E/'judge-causal-mask-20261122/work').glob('*'):
 if p.is_file() and 'selected' in p.name:extra.add(p.name)
signed=E/'dream-signed-20261215/inputs/frame.json'
assert filehash(signed)=='88b6bd1be625e16020518970792b29e3964a134a78e8badf3c7946c5da00f47e'
prior=read(signed);assert prior['prior']==audit and all(filehash(E/f)==h for f,h in prior['extra'].items())
denied=set();oldindex=Index()
for seq in prior['intake'].values():
 for item in seq:
  denied.add(item['id']);oldindex.add(item['q'])
assert len(denied)==144
groups={};counts=Counter();initial=Counter()

for k in ['plan','concept','creative']:
 pool=[]
 for s in rows:
  if s['bucket']!=k or s['root_id'] in exclude:continue
  q=questions[s['source_id']]
  if digest(q) in train or near.hit(q) or q.strip()!=q or not 48<=len(q)<=320 or '<|' in q or re.search(r'(?i)https?://|[@<>]|[^\s]\.[a-z]{2,3}/',q):continue
  assert s['root_id']==s['source_id'] and s['question_sha256']==digest(q)
  initial[k]+=1
  if s['source_id'] in denied or oldindex.hit(q):continue
  pool.append(dict(kind=k,id=s['source_id'],q=q,priority=digest('dream-fresh-20261216/'+s['source_id'])))
 counts[k]=len(pool);groups[k]=sorted(pool,key=lambda t:t['priority'])
assert initial==prior['after_fence']
files=[signed,F,V,prev,T/'withheld/selection.json',T/'src/frame.py',T/'src/common.py',Path(panel.__file__),*sorted((E/'judge-stage1-20261119/rebuild/data').glob('*/*.jsonl'))]
d=dict(source=SRC_SHA,revision=REV,prior=audit,extra={str(x.relative_to(E)):filehash(x) for x in files},after_fence=counts,initial=initial,excluded_previous=len(denied),intake=groups)
f=R/'inputs/frame.json'
if f.exists():assert read(f)==d
else:f.write_text(json.dumps(d,ensure_ascii=False,sort_keys=True))
print(counts, filehash(f))

