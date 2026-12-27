"""Descriptive diagnostic on frozen candidate pairs, not a new selector or training input."""
from pathlib import Path
import json,sys,collections,statistics,math
C=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(C.parent/'src'))
from select_pool import get,store,pin,archive
fd=archive/'ours/x/pipeline_data/iter1'
pools={'a':'rejected','b':'chosen','f':'future'}
sc={k:get(fd/('1_'+n+'_conf.json')) for k,n in pools.items()}
base={k:get(fd/('1_'+n+'_judgement.json')) for k,n in pools.items()}
raw=[json.loads(s) for s in (fd/'D2/train.json').read_text().splitlines() if s.strip()]
items=get(C/'checks/inventory.json');rows=get(C/'rows.json')
external=next(archive.glob('dl/x/tsr-reproduction-*/src/tsr_conf.py'))
sources=[external]+[fd/('1_'+n+'_'+t+'.json') for n in pools.values() for t in ('conf','judgement')]
def one(i,oc):
 if len(oc)!=1:return None
 k,j=oc[0]
 ref=base[k][i]
 if not len(sc[k][i])==len(ref['responses'])==len(ref['scores'])==7:return None
 u=sc[k][i][j];assert u['s']==ref['scores'][j]
 if u['s']==None or u['dec'] or not u['pd'] or u['s']!=int(u['s']) or u['s'] not in range(6) or u['p']==None:return None
 assert u['pd'][str(int(u['s']))]==u['p']
 return u['s'],u['p']
pairs={}
for key,r in rows.items():
 if r['risk']:continue
 i=int(key);w=next(m['content'] for m in reversed(raw[i]['chosen']) if m['role']=='assistant')
 pos=one(i,[(k,j) for k in 'bf' for j,t in enumerate(base[k][i]['responses']) if t.strip()==w.strip()])
 for cid,z in r['items'].items():
  neg=one(i,items[key]['candidates'][cid]['occurrences'])
  if not pos or not neg:continue
  s,p=pos;t,v=neg
  if s==t:
   assert z['gap']==0
   pairs[cid]=dict(q=i,score=s,p_diff=p-v,near_one=min(p,v)>.99,cap=max(z['length'],z['L'])<=2500)
def diagnostics(cap):
 agg=collections.Counter();ids=collections.defaultdict(list)
 for key,r in rows.items():
  if r['risk']:continue
  for k,x in r['items'].items():
   if cap and max(x['length'],x['L'])>2500:continue
   if x['gap']==0:agg['ties']+=1
   if k not in pairs:continue
   agg['bound']+=1
   a=pairs[k];assert not cap or a['cap']
   agg['both_over_99']+=int(a['near_one'])
   if a['score']==5:
    agg['both_5']+=1
    if x['label'].startswith(('chosen','other')):
     d=a['p_diff']*(1 if x['label'].startswith('chosen') else -1)
     agg['direction_agreed']+=1
     agg['success' if d>0 else 'failure' if d<0 else 'equal']+=1
     ids[key].append(1 if d>0 else 0 if d<0 else .5)
 return dict(counts=agg,nq=len(ids),per_topic_mean_correct=statistics.mean(statistics.mean(a) for a in ids.values()))
doc=dict(all=diagnostics(False),cap=diagnostics(True),bindings={str(x.relative_to(archive)):pin(x) for x in sources},pairs=pairs,method='Post hoc. Only unique, nondecimal, aligned source slots with archived token probabilities. Same score, 5 vs 5. Higher raw p(5) matches direction? Exact p tie counts 0.5 by question. Does not establish authorship of historical files. No training, no reranking by labels.',script=pin(Path(__file__)))
store(C/'checks/confidence.json',doc)
print(doc['all'],doc['cap'])

