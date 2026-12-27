"""Independent enumeration of actual slot draws with bit sets. No combinatorial formula or one-dimensional DP."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
G=get('checks/budget.json');packed=get('checks/budget-rows.json')
measured=get('checks/recovered.json')
src=old('supply','rows.json');score=old('disagreement','checks/intake.json')
board=get('checks/linked.json')
assert sha(R/'checks/budget-rows.json')==G['rows_sha']
combos=[(a,b)for i in [3,4]for a in itertools.combinations(range(7),i) for b in itertools.combinations(range(7),7-i)]
n=len(combos);assert n==2450 and len(set(combos))==n
sel={(i,j):sum(1<<k for k,row in enumerate(combos)if j in row[i]) for i in [0,1]for j in range(7)}
candidates=defaultdict(dict)
def bits(k):
 z=board[k];v=measured[k];b=packed[k];masks=defaultdict(int);sides=defaultdict(set);withdraw=0;rcount=0
 reverse={f:i for i,f in z['ids'].items()}
 for i,kind in enumerate('HB'):
  assert sorted(t['slot']for t in src[k][kind])==list(range(7))
  for w in src[k][kind]:
   if w['answer']==z['ids']['R'] and i==0:
    withdraw |= sel[i,w['slot']];rcount+=1
   if not(w['reason']=='eligible' and w['score']==5 and w['L']<=2500):continue
   u=reverse[w['answer']];sides[u].add(i);masks[u]|=sel[i,w['slot']]
 assert bool(withdraw)==(score[k]['R_source']=='Mi')
 assert b['input']['r']==rcount
 safe={x for x in masks if 'R'in v['N'] and x in v['Y']}
 known={x for x in safe if x+'>R'in v['wins']}
 unknown={x for x in safe if x+'>R'not in v['measured']}
 assert sorted(known)==b['positive']and sorted(unknown)==b['unknown']
 for case in ('fixed','paid'):
  block=(1<<n)-1 if case=='fixed' or not withdraw else withdraw
  order=sorted(unknown);rows=[]
  for j in range(1<<len(order)):
   good=known|{name for w,name in enumerate(order)if j&(1<<w)}
   view=0;labels=set()
   for name in good:view|=masks[name];labels.update(sides[name])
   v0=(block&view).bit_count();v1=n if 0 in labels else 0;v2=n if 1 in labels and block==(1<<n)-1 else 0
   rows.append([v0,v1,v2,v0-v1,v0-v2,v1-v2,max(v1-v2,0),max(v2-v1,0),min(v1,v2)])
  assert b['spec'][case]['vector_sha']==hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
  candidates[case][k]=rows
for k in board:bits(k)
tests=0;total=0
for group in ('all','overlap_removed','M0','Mi'):
 names=[i for i,d in packed.items()if group in ('all',d['origin'])or(group=='overlap_removed'and d['keep'])]
 for case in ('fixed','paid'):
  tt=G[group][case]; assert len(names)==tt['n']
  units=Counter();tot=[0,0,0];idx={}
  for key in ('lower','upper'):idx[key]=Counter()
  dp={(0,0):(0,0)}
  for i in names:
   rows=candidates[case][i];u=tt['attainment'][i]
   for j,v in enumerate(rows[u][:3]):tot[j]+=v
   extremes={}
   for j,col in zip(('mix','h','b','mix_h','mix_b','h_b','h_only','b_only','both'),zip(*rows)):
    idx['lower'][j]+=min(col);idx['upper'][j]+=max(col)
   for r in rows:
    key=tuple(r[1:3])
    x,y=extremes.get(key,(r[0],r[0]))
    extremes[key]=min(r[0],x),max(r[0],y)
   nxt={}
   for (h,b),(l0,h0) in dp.items():
    for (a,e),(v,w)in extremes.items():
     key=h+a,b+e
     x,y=nxt.get(key,(n*len(names)+1,-1))
     nxt[key]=min(x,v+l0),max(y,w+h0)
   dp=nxt
  m,two,other=tot
  assert m-max(two,other)==tt['upper']['mix_stronger']
  idx['upper']['mix_stronger']=max(hi-max(h,b) for (h,b),(lo,hi)in dp.items())
  idx['lower']['mix_stronger']=min(lo-max(h,b)for (h,b),(lo,hi)in dp.items())
  for bound,x in idx.items():assert tt[bound]==dict(x)
  tests+=1;total+=len(dp)
result=dict(verified=True,per_source_choices=n,source_assignments=sum(len(a)for a in candidates['fixed'].values()),conceptual_slot_worlds=n*sum(len(a)for a in candidates['fixed'].values()),
           policies=2,aggregate_states=total,panel_checks=tests,pins=records,sha=sha(R/'checks/budget.json'))
save('checks/budget-audit.json',result)
print({k:v for k,v in result.items() if k not in ('pins','sha')})
