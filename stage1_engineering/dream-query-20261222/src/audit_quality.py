"""Recreate sets, success intersections and deltas from the earlier analysis tables."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys
assert sys.flags.isolated and __debug__
d=Path(__file__).resolve().parents[1]
def load(f):return json.loads((d/f).read_bytes())
q=load('checks/anchor-quality.json')
o=load('../dream-opportunity-20261216/rows.json')
approve=load('../dream-disagreement-20261216/rows.json')
old=load('checks/anchor-audit.json')
assert hashlib.sha256((d.parent/'dream-opportunity-20261216/rows.json').read_bytes()).hexdigest()==old['old_pairs_hash']
assert hashlib.sha256((d.parent/'dream-disagreement-20261216/rows.json').read_bytes()).hexdigest()==old['input_pins']['rows.json']
ids={k for k,v in o.items() if 'HR'in v['directions'] and 'BR'in v['directions']}
def edge(k,t):
 v=o[k]['directions'][t]
 if None in v:return None
 return range(min(v),max(v)+1)
def defeats(k,t):
 return edge(k,t) is not None and edge(k,t).start>0
def gains(k):
 h,b=edge(k,'HR'),edge(k,'BR')
 return bool(b and h and b.stop<=h.start)
chosen=dict(B=set(),H=ids,direct={k for k in ids if edge(k,'BH') and edge(k,'BH').stop<=0},
 strict={k for k in ids if defeats(k,'HR')and edge(k,'BR') and edge(k,'BR').stop<=0},ordinal={k for k in ids if gains(k)})
no={k for k in ids if approve[k]['votes']['R']=='NN'}
ret={}
for p in 'BH':
 ok={k for k in ids if approve[k]['votes'][p]=='YY'}
 w={k for k in ids if defeats(k,p+'R')}
 ret[p]=[ok,ok&no,ok&w,ok&no&w]
end={}
for name,sel in chosen.items():
 end[name]=[(b-sel)|(ht&sel) for b,ht in zip(ret['B'],ret['H'])]
end['ceiling']=[u|v for u,v in zip(ret['B'],ret['H'])]
assert q['policy']=={k:[len(r)for r in out] for k,out in end.items()}
assert q['changes']=={k:[[len(v-b),len(b-v)]for v,b in zip(end[k],ret['B'])]for k in ['strict','ordinal','direct']}
def count(x):return len(x)
more=end['ordinal'][0]-end['strict'][0]
again={k for k in ids if approve[k]['votes']['R']=='YY'}
result=dict(verified=True,aggregate_sizes=24,changes=12,incremental_approved=len(more),incremental_R_approved=len(again&more),incremental_R_rejected=len(no&more),incremental_H_beats_R=len({k for k in more if defeats(k,'HR')}),additional_direct_vs_strict_filtered=len(end['direct'][3]-end['strict'][3]),lost_direct_vs_strict_filtered=len(end['strict'][3]-end['direct'][3]))
t=d/'checks/anchor-check.json';data=json.dumps(result,sort_keys=True,indent=1)+'\n'
if t.exists():assert t.read_text()==data
else:
 with t.open('x')as f:f.write(data)
print(result)
