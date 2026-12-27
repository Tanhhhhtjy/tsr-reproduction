"""Ancillary support accounting for the 19/21 failures. No judgments added."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import T,O,D,R,get,store,pin,sha
main=get(T/'rows.json');other=get(O/'rows.json');here=get(R/'rows.json');slot=get(O/'checks/slots.json');new=get(R/'checks/index.json');meta=get(T/'checks/rows.json')
ids={i for i,r in here.items() if not r['risk'] and r['status'] in {'all_failed','no_other'}}
cand={i:[] for i in ids}; exc={}
for side in ('chosen','future','rejected'):
 f=D/f'data/iter1/1_{side}_judgement.json'
 assert pin(f)==get(R/'protocol.json')['input'][side]
 a=get(f)
 for i in ids:
  for t in a[int(i)]['responses']:
   if sha(t)==meta[i]['negative']:exc[i]=t.strip()
   if side!='rejected':cand[i].append(t)
res={};missing=[]
for i in ids:
 assert main[i]['D1']==main[i]['D2']=='NN' and not main[i]['risk'] and not other[i]['risk']
 assert len(cand[i])==len({t.strip() for t in cand[i] if t.strip()})==14
 graded={meta[i]['D1'],meta[i]['D2']}
 for d,m,name in [(other,slot,'sha256'),(here,new,'answer')]:
  assert all(v=='NN' for v in d[i]['marks'].values())
  graded.update(m[c][name] for c in d[i]['marks'])
 blocked=[t for t in cand[i] if t.strip()==exc[i]]
 long=[t for t in cand[i] if t.strip()!=exc[i] and len(t)>2500]
 allowed=[t for t in cand[i] if t.strip()!=exc[i] and len(t)<=2500]
 assert {sha(t) for t in allowed}==graded
 assert len(long)+len(blocked)+len(graded)==14
 res[i]=dict(all_legal=len(graded),over_cap=len(long),negative=len(blocked),full=len(graded)==14)
def n(k):return sum(r[k] for r in res.values())
z=dict(scope='after blind review; all legal answers counted for double-negative-only topics, exclusions disjoint, unchanged verdicts',n=len(res),slots=len(res)*14,all_legal=n('all_legal'),over_cap=n('over_cap'),at_least_1_long=sum(x['over_cap']>0 for x in res.values()),negative=n('negative'),full=n('full'),at_least_13=sum(x['all_legal']>=13 for x in res.values()),rows=res,code=pin(Path(__file__)))
store(R/'checks/extent.json',z);print({k:v for k,v in z.items() if k!='rows'})

