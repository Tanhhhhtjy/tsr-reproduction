"""Post hoc availability only. No output text. No evidence of quality by availability."""
from pathlib import Path
import sys,statistics,collections,hashlib,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import get,pin,sha,put,R,E,P,S,D
spec=get(R/'protocol.json')
for k in ('score_validation.py','length_pairing.py'):
 assert pin(S/k)==spec['bindings'][str((S/k).relative_to(P))]
sys.path.insert(0,str(S))
from score_validation import remove_invalid_candidates
raw=get(R/'checks/rows.json');draw=get(R/'rows.json')
ids={k for k,v in draw.items() if v['pair']=='NN' and not v['risk']}
assert len(ids)==get(R/'summary.json')['main']['both_fail']
keep={i:{} for i in ids};high={i:{} for i in ids}
for n in ('chosen','future'):
 p=D/f'data/iter1/1_{n}_judgement.json'
 assert pin(p)==spec['bindings'][str(p.relative_to(P))]
 arr=get(p)
 for i in ids:
  z=raw[i];row=remove_invalid_candidates(arr[int(i)])
  assert sha(row['prompt'])==z['q']
  exc={w.strip() for w in row['responses'] if sha(w) in (z['D1'],z['D2'],z['negative'])}
  keep[i][n]=[(t.strip(),s) for t,s in zip(row['responses'],row['scores']) if t.strip() and len(t)<=2500]
  high[i][n]=exc
pr=D/'data/iter1/1_rejected_judgement.json'
assert pin(pr)==spec['bindings'][str(pr.relative_to(P))]
prev=get(pr)
out={}
for i in ids:
 exc=high[i]['chosen']|high[i]['future']|{w.strip() for w in prev[int(i)]['responses'] if sha(w)==raw[i]['negative']}
 assert len(exc)==3
 by={n:{t for t,s in entries if t not in exc and s==5} for n,entries in keep[i].items()}
 all_texts={t for entries in keep[i].values() for t,s in entries if t not in exc}
 out[i]=dict(current=len(by['chosen']),temporary=len(by['future']),both_sources=len(by['chosen']&by['future']),distinct_fives=len(by['chosen']|by['future']),all_valid=len(all_texts))
def describe(k):
 t=[z[k] for z in out.values()]
 return dict(total=sum(t),with_options=sum(x>0 for x in t),min=min(t),median=statistics.median(t),max=max(t),at_least_three=sum(x>=3 for x in t))
res=dict(note='Ancillary. Same raw inputs; distinct within topic after stripping. Only valid scores, nonempty <=2500 chars, different from both chosen texts and fixed negative. Pre-safety counts; not evaluated or released.',posthoc=True,n=len(ids),rows=out,counts={k:describe(k) for k in ['current','temporary','both_sources','distinct_fives','all_valid']},code=pin(Path(__file__)))
put(R/'checks/nn-inventory.json',res);print(res['counts'])
