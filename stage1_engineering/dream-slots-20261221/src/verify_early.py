"""Use final winners as prefix lengths, original receipts as token counters. Zero accelerated execution."""
from pathlib import Path
import os,sys,json,hashlib,collections,math
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];F=R.parent/'dream-fresh-20261216'
def f(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
orig={str(Path(s[66:])):s[:64] for s in (F/'SHA256SUMS').read_text().splitlines() if s}
used={}
def source(name):
 p=F/name;assert f(p)==orig[name];used[name]=orig[name];return read(p)
c=R/'checks';early=read(c/'early.json')
assert early['code']==f(R/'src/early.py') and early['rows']==f(c/'early-rows.json') and early['plan']==f(R.parent.parent/'analysis'/R.name/'COST.md')
b=read(c/'binding.json')
assert f(F/'SHA256SUMS')==b['upstream'][str((F/'SHA256SUMS').relative_to(R.parent.parent))]
proof=source('checks/independent-all.json')
rows={x['root']:x for x in read(c/'early-rows.json')}
first={q['root']:{k:q[k]['choice']['key'] if q[k]['choice'] else None for k in 'hb'} for q in source('run/questions-measured.json')}
assert len(first)==459 and rows.keys()==first.keys()
ratings={r['key']:r for r in source('run/scores.json') if r['root'] in rows}
slots={(r['root'],r['arm'],r['slot']):r for r in source('run/slots.json') if r['root'] in rows}
actual={};prefill=collections.Counter();count=collections.Counter()
for name in sorted(proof['requests']):
 z=source('raw/'+name+'.json')
 assert used['raw/'+name+'.json']==proof['requests'][name]['sha256']
 for t in z['rows']:
  k=t['id']
  if name.startswith('j'):
   if k not in ratings:continue
   key=k;entry=ratings[k]
  else:
   if k not in rows:continue
   key=(k,name[0],t['slot']);entry=slots[key]
  assert entry['tokens']==len(t['token_ids']) and t['output_hash']==entry['sha'] and key not in actual
  actual[key]=(len(t['prompt_ids']),len(t['token_ids']))
assert len(actual)==6426+5592
tc=collections.Counter()
for i,y in first.items():
 for a,w in y.items():
  requests=[slots[i,a,j] for j in range(7)]
  winners=[r for r in requests if r['key']==w]
  if w:
   assert len(winners)==1 and ratings[w]['score']==5
   pos=winners[0]['slot'];n=pos+1
   assert not any(not r['excluded'] and ratings[r['key']]['score']==5 for r in requests[:pos])
  else:
   n=7;assert all(r['excluded'] for r in requests)
  assert rows[i][a]['slot']==(n-1 if w else None)
  for k,end in [('all',7),('first',n),('waves',[0,1,2,4,4,7,7,7][n])]:
   keys=[t['key'] for t in requests[:end] if t['excluded'] is None]
   left=[actual[i,a,j] for j in range(end)]
   right=[actual[x] for x in keys]
   counts=dict(drafts=end,draft_out=sum(y for x,y in left),ratings=len(keys),rating_out=sum(y for x,y in right))
   assert rows[i][a][k]==counts
   for p in (a,'hb'):
    for nm,v in counts.items():tc[p,k,nm]+=v
    prefill[p,k,'draft']+=sum(x for x,y in left)
    prefill[p,k,'rating']+=sum(x for x,y in right)
  count[a]+=1
for (p,k,m),v in tc.items():assert v==early['results'][p][k][m]
out=dict(verified=True,all_requests=len(actual),winners_and_empty=count,receipt_origins=used,source=f(c/'early.json'),code=f(Path(__file__)),prefill={'.'.join(k):v for k,v in prefill.items()})
dest=c/'early-independent.json';blob=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
if dest.exists():assert blob==dest.read_bytes()
else:
 with dest.open('xb') as g:g.write(blob)
print(count,len(actual),out['prefill'])

