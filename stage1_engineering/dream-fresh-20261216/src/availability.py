"""Descriptive only, after preregistered decision. No new inference, grades or alternative eligibility."""
from pathlib import Path
import sys,collections,itertools,math
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def both(row):
 return min(row[a]['available'] for a in 'hb')
def cut(row,a):
 d=row[a]
 return d['cover'] and d['read']<=both(row)
def tab(rows,x):
 ctr=collections.Counter(''.join(str(int(x(r,a))) for a in 'hb') for r in rows)
 h=sum(x(r,'h') for r in rows);b=sum(x(r,'b') for r in rows)
 assert b-h==ctr['01']-ctr['10']
 return dict(n=len(rows),h=h,b=b,only_h=ctr['10'],only_b=ctr['01'],both=ctr['11'],neither=ctr['00'],net=b-h)
def bounds(n,m,t):
 # t is observed first hit, one-based, 0 = exhausted. m places incl. fixed choice, uniform after choice.
 if not m or not t:return [Fraction(0)]*2
 if t==1:return [Fraction(1)]*2
 assert 2<=t<=n and m<=n
 return [Fraction(m-1,n-1),1-Fraction(math.comb(t-2,m-1),math.comb(n-1,m-1))]
def hardcheck():
 ntests=0
 for n in range(8):
  for m in range(n+1):
   for t in range(n+1):
    # enumerated completion of ALL unseen bits, independently of the analytic bound
    known=[False]*n if t==0 else [False]*(t-1)+[True]
    ext=[]
    for tail in itertools.product([False,True],repeat=n-len(known)):
     world=known+list(tail)
     outcomes=[int(world[0] or any(world[k] for k in subset)) for subset in itertools.combinations(range(1,n),m-1)] if m else [0]
     ext.append(Fraction(sum(outcomes),len(outcomes)))
    assert [min(ext),max(ext)]==bounds(n,m,t)
    ntests+=1
 return ntests
def summarize(rows):
 caps={};interval={}
 for a in 'hb':
  items=[r[a] for r in rows]
  caps[a]=dict(legal=sum(d['available'] for d in items),overcap=sum(d['cap'] for d in items),attempts=7*len(rows),
    at_least_one_overcap=sum(d['cap']>0 for d in items),uncovered_with_cap=sum(d['cap']>0 and not d['cover'] for d in items),
    length_sum=sum(d['total_chars'] for d in items),extra_hit=sum(d['cover'] and not cut(r,a) for d,r in zip(items,rows)),
    rescue_ranks=[sum(d['cover'] and d['read']==i for d in items) for i in range(1,8)])
  w=[bounds(r[a]['available'],both(r),r[a]['read'] if r[a]['cover'] else 0) for r in rows]
  interval[a]=[sum(v[i] for v in w) for i in range(2)]
 interval['net']=[interval['b'][0]-interval['h'][1],interval['b'][1]-interval['h'][0]]
 full=tab(rows,lambda r,a:r[a]['cover'])
 equal=tab(rows,cut)
 assert full['net']==equal['net']+caps['b']['extra_hit']-caps['h']['extra_hit']
 return dict(cap=caps,all_eligible=full,first=tab(rows,lambda r,a:r[a]['choose']),same_prefix=equal,
  uniform_after_first_expectation={k:[float(y) for y in v] for k,v in interval.items()},
  common_counts=dict(sorted(collections.Counter(str(both(d)) for d in rows).items())))
def run():
 r=read(R/'run/results.json')
 assert read(R/'checks/independent-all.json')['hash']==hfile(R/'run/results.json')
 data=read(R/'run/questions-measured.json');orders=read(R/'run/order.json');y=read(R/'run/votes.json')
 kept=set(row['root'] for row in data);assert len(kept)==len(data)==r['n']
 seen=collections.defaultdict(list)
 for s in read(R/'run/slots.json'):
  if s['root'] in kept:seen[s['root'],s['arm']].append(s)
 matches=0
 for d in data:
  for a in 'hb':
   root=d['root'];o=orders[root][a];pool=seen[root,a]
   assert len(pool)==7 and sum(v['chars'] for v in pool)==d[a]['total_chars']
   assert sum(v['chars']>2500 for v in pool)==d[a]['cap']
   assert len(o['order'])==d[a]['available']==sum(not v['excluded'] for v in pool)
   assert (o['order'][0] if o['order'] else None)==o['first']
   approved=False
   for k in o['order'][:both(d)]:
    assert k in y
    if y[k]==['Y','Y']:
     approved=True;break
   assert approved==cut(d,a)
   matches+=1
 comparison={'all':summarize(data)}
 for k in K:comparison[k]=summarize([d for d in data if d['kind']==k])
 def group(row):
  p,q=(row[a]['available'] for a in 'hb')
  if p==q==7:return 'both7'
  return 'equal_lt7' if p==q else 'less_b' if p>q else 'more_b'
 bycount={k:summarize([d for d in data if group(d)==k]) for k in ['both7','equal_lt7','less_b','more_b']}
 assert sum(v['all_eligible']['n'] for v in bycount.values())==r['n']
 onelost={k:summarize([d for d in data if d['joint']==k]) for k in ['10','01','11','00']}
 assert sum(v['all_eligible']['n'] for v in onelost.values())==r['n']
 c=comparison['all'];t=c['all_eligible']
 for k in ['n','h','b','net','both','neither']:assert t[k]==r['paired']['cover'][k]
 for a in 'hb':assert c['cap'][a]['legal']==r['properties'][a]['legal_distinct']
 obj=dict(posthoc=True,decision_unchanged=r['decision'],description='First min(available M1,available Mf1) in each frozen review order, counting no opportunity as zero. Selection remains first. No new review or imputation. Bounds for a hypothetical uniform order after the fixed first take extrema over all unobserved strict approvals. Not an interval for sampling error, no causal interpretation.',inputs={x:hfile(R/x) for x in ['run/results.json','run/questions-measured.json','run/order.json','run/votes.json','run/slots.json']},program=hfile(Path(__file__)),comparison=comparison,availability=bycount,paired=onelost,full_queue_rechecked=matches,brute_force_bound_tests=hardcheck())
 write(R/'checks/availability-descriptive.json',obj)
 print('Prefix accounting',matches,c['same_prefix'],'net expectation range',c['uniform_after_first_expectation']['net'])
if __name__=='__main__':run()
