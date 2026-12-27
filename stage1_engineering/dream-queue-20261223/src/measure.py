"""Post-generation review budgets. Equal per-topic cap is primary."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from queues import *
data=bag();N=len(data)
def assess(ds,k,match=True,ci=False):
 orig=[visit(d,'H'*k,match,True)for d in ds]
 s=dict(H=count(orig))
 for key,t in [('HT','HTHTHTH'),('TH','THTHTHT')]:
  new=[visit(d,t[:k],match)for d in ds]
  if match:assert all(a[-1]==b[-1]for a,b in zip(orig,new))
  s[key]=dict(**count(new),paired=matched_stats(ds,orig,new,ci))
 return s
def gamma(ds):
 ref=[visit(d,'H'*7,True,True)for d in ds];a=count(ref);e=Counter();group={}
 for path in scripts():
  z=[visit(d,path)for d in ds]
  r=count(z);assert r['seats']==a['seats']
  e[(r['dual'],r['reads'])]+=1
  g=group.setdefault(path.count('T'),defaultdict(list))
  for name in ('dual','reads','T_actual','single_agree_128','single_reads_128'):g[name].append(r[name])
 def best(k):return max([y for y,t in e if t<=k],default=None)
 def cheapest(y):return min([t for x,t in e if x>=y],default=None)
 return dict(per_count={str(k):{f:[min(v),max(v)]for f,v in ms.items()} for k,ms in group.items()},
    histogram=[[y,r,n]for (y,r),n in sorted(e.items())],unique=len(e),n=sum(e.values()),max_dual=max(y for y,t in e),min_reads=min(t for y,t in e),
    max_within=best(a['reads']),min_equal=cheapest(a['dual']),min_strict=cheapest(a['dual']+1),
    strictly_better=sum(n for (y,t),n in e.items()if y>a['dual']and t<=a['reads']),
    weakly_better=sum(n for (y,t),n in e.items()if y>=a['dual']and t<a['reads']))
def make():
 # 7,459 and each sensitivity precommitted. No new judge/temperature/candidate.
 assumptions={'both_full':[x for x in data if x['H']['n']==x['T']['n']==7],
     'both_fives':[x for x in data if all(x[j]['n']>0 and x[j]['all5'] for j in 'HT')]}
 assert all(assumptions.values())
 main={str(k):assess(data,k,True,True)for k in range(1,8)}
 hero=main['7']
 reference=get('checks/binding.json')['known']
 assert [q['H']['dual']for q in main.values()]==reference['H']
 assert [q['H']['reads']for q in main.values()]==list(accumulate(reference['H_checks']))
 cond={k:assess(g,7,True,True)for k,g in assumptions.items()}
 cond['seven_without_H_cap']=assess(data,7,False,True)
 ok=all(hero[k]['paired']['supported']for k in ['HT','TH'])
 return dict(primary=hero,curve=main,all_orders=gamma(data),sensitivity=cond,independent_study_eligible=ok,
             route='REVIEW_ONLY' if ok else 'NO_MIXED_QUEUE_SUPPORT',known=reference,denominator=quantum)
s=make()
print(s['route'])
for k,z in s['curve'].items():
 print(k,*[(key,v['dual'],v['reads'],v['single_agree_128']/128,v.get('paired',{}).get('ci95_net'))for key,v in z.items()])
print({k:y for k,y in s['all_orders'].items()if k not in ('histogram','per_count')})
record('checks/metrics.json',dict(summary=s,assets=used,source={k:sha(R/'src'/(k+'.py'))for k in ('base','bind','measure','queues')}))

