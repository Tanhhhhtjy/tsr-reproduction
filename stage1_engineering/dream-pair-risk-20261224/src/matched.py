"""Post-hoc comparison of composition and the two stand-alone assessments."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import *
extra=dict([bound(A/'CHECKS.md','f1a4772bd34f78b266512bcd2e2e259db1c99aaa582af4ea10b639c772850172')])
def single(r,k,j):
 return r[k][j] if j>=0 else r[k][0]if len(set(r[k]))==1 and r[k][0]!='U' else 'U'
def astate(r,j):
 return single(r,'pos',j)+single(r,'neg',j)
def cells(rows,j):
 return {s:count([r for r in rows if astate(r,j)==s])for s in [''.join(x)for x in product('YNU',repeat=2)]}
def strata(r):return r['origin']+'-'+str(r['small'])+'-'+str(r['longer'])
def alert_dist(rows,k,quota):
 # Marginal admission probability per unordered response grade type for one review of each answer.
 many=Counter(tuple(sorted(codes(z,k)))for z in rows)
 take={}
 for g in many:
  hist=many.copy();hist[g]-=1
  probs=Counter({(0,0,0):1})
  for u,n in hist.items():
   for j in range(n):
    nxt=Counter()
    for vals,f in probs.items():
     for v in u:
      m=list(vals);m[v]+=1
      nxt[tuple(m)]+=f
    probs=nxt
  assert sum(probs.values())==2**(len(rows)-1)
  num=F(0)
  for counts,v in probs.items():
   for level in g:
    num+=F(v*min(counts[level]+1,max(0,quota-sum(counts[level+1:]))),counts[level]+1)
  take[g]=num/(1<<len(rows))
 expected=[take[tuple(sorted(codes(r,k)))]for r in rows]
 assert sum(expected)==quota
 return expected
def match(rows,k):
 probs=alert_dist(rows,k,14)
 def exp(vv):
  return {t:sum((v for v,r in zip(vv,rows)if r['y']==t),F(0))for t in table}
 cells=sorted({strata(r) for r in rows})
 m={tag:sum((p for p,r in zip(probs,rows)if tag==strata(r)),F(0)) for tag in cells}
 c={tag:count([r for r in rows if strata(r)==tag])for tag in cells}
 nn={tag:sum(c[tag].values())for tag in cells}
 same=exp([m[strata(r)]/nn[strata(r)]for r in rows])
 act=exp(probs)
 assert sum(act.values())==sum(same.values())==14
 summary=json.loads((R/'summary.json').read_bytes())
 name='H'if rows==groups['H']else 'B'
 assert {t:number(act[t])for t in table}==summary['comparisons'][name]['at_budget'][k]
 return dict(by_cell={tag:dict(size=nn[tag],votes=c[tag],allocation=number(m[tag]))for tag in cells},
             observed={t:number(act[t])for t in table},composition={t:number(same[t])for t in table},diff={t:number(act[t]-same[t])for t in table},
             cells_with_conflict=sum(bool(c[tag]['reverse']and c[tag]['forward']) for tag in cells),
             topics_in_conflict_cells=sum(nn[tag]for tag in cells if c[tag]['reverse']and c[tag]['forward']))
def union(j):
 vals={}
 for signal in ('YN','NY','NN','YY','opp'):
  events=[]
  for a,b in zip(groups['H'],groups['B']):
   hits=[]
   for r in (a,b):
    x=astate(r,j)
    if x!=signal and (signal!='opp' or x not in ('YN','NY')):continue
    if x in ('NN','YY'):hits.append(r['y'])
    elif r['y']=='open':hits.append('unresolved')
    elif (x=='YN')==(r['y']=='forward'):hits.append('match')
    else:hits.append('conflict')
   if hits:events.append(hits)
  vals[signal]=dict(n=len(events),both=sum(len(f)==2 for f in events),joint=dict(Counter('+'.join(sorted(set(f)))for f in events)))
  if signal not in ('NN','YY'):
   out=vals[signal]
   out.update(all_match=sum(set(f)=={'match'}for f in events),any_mismatch=sum('conflict'in f for f in events),unresolved_only=sum('unresolved'in f and 'conflict'not in f for f in events))
   assert out['all_match']+out['any_mismatch']+out['unresolved_only']==out['n']
 return vals
if __name__=='__main__':
 cuts={name:{k:match(rows,k)for k in seq}for name,rows in groups.items()}
 allv={str(j):dict(counts={n:cells(g,j)for n,g in groups.items()},union=union(j))for j in (-1,0,1)}
 print(save('checks/matched.json',dict(added=extra,cost=cuts,opinions=allv)))
 for s,d in cuts.items():
  for k,q in d.items():print(s,k,q['cells_with_conflict'],q['topics_in_conflict_cells'],[(z,round(q['composition'][z]['value'],3),round(q['diff'][z]['value'],3))for z in table])
 for i,x in allv.items():
  print(i,x['union']['opp'])
  print('NY,YN',x['union']['NY'],x['union']['YN'])
  for s in 'HB':print(s,[(z,x['counts'][s][z])for z in ['YN','NY','NN']])
