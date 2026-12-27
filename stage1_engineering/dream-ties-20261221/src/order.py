"""Auxiliary risk only. Bound alternate-order coverage and separate earlier discovery from extra coverage."""
import math,sys,itertools
from pathlib import Path
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
assert local('checks/reserve-independent.json')['verified']
mix=archive(V,'checks/mix-rows.json')
old=archive(V,'checks/mix-bounds.json')['results']['bygroup']
tab={t['root']:t for t in mix}
data=local('checks/reserve-rows.json')
assert set(tab)==set(x['root'] for x in data)
fresh={t['root']:t for t in archive(V,'checks/order-rows.json') if t['arm']=='fresh_h'}
votes=archive(F,'run/votes.json')
def count(rec):
 r=rec['n_available']-1
 if rec['picked']:return (Fraction(1),Fraction(1),0)
 c=tab[rec['root']]['H']
 if not rec['got_at']:
  assert c['n']==c['unread']==0
  return Fraction(0),Fraction(0),0
 assert r>0 and c['n']==1 and rec['got_at']>=2
 return Fraction(1,r),Fraction(1+c['unread'],r),int(r>1)
def enum(t):
 q=t['root'];h=fresh[q]['score_key'];ks=[k for k in fresh[q]['legal'] if k!=h]
 if h and votes[h]==['Y','Y']:return (1,1,0)
 if not ks:return (0,0,0)
 free=[k for k in ks if k not in votes]
 result=[]
 known=[k for k in ks if k in votes and votes[k]==['Y','Y']]
 for codes in itertools.product([0,1],repeat=len(free)):
  y=set(known+[k for k,x in zip(free,codes) if x])
  result.append(sum(Fraction(k in y,len(ks)) for k in ks))
 return min(result),max(result),int(len(ks)>=2 and bool(known))
def run(t):
 z=[count(x) for x in t];assert z==[enum(x) for x in t]
 low,high,unc=map(sum,zip(*z))
 n=len(t);w=math.sqrt(unc*math.log(40)/2)
 observed=sum(x['picked'] or x['alt']=='Y' for x in t)
 other=sum(x['picked'] or x['next']=='Y' for x in t)
 assert low<=high
 step=Counter(x['got_at'] for x in t if x['next_only'])
 before=sum(x['got_at']>0 and x['picked']==False and x['next']=='Y' for x in t)
 novel=sum(x['got_at']==0 and x['next']=='Y' for x in t)
 assert step[0]==novel
 assert before+novel==sum(bool(x['next_only'] or x['both']) for x in t)
 support=[sum(r['got_at']>0 and r['got_at']<=k or r['next']=='Y' for r in t) for k in range(1,8)]
 marginal=[v-sum(0<x['got_at']<=k for x in t) for k,v in enumerate(support,1)]
 return dict(n=n,reference=observed,later=other,expected_uniform_range=[float(low),float(high)],fractions=[str(low),str(high)],random_topics=unc,radius=w,
   uniform_Hoeffding_intersection=[max(float(low),observed-w),min(float(high),observed+w)],
   arbitrary_reorder_range=[sum(l==1 for l,u,_ in z),sum(u>0 for l,u,_ in z)],
   later_added_already_current=before,later_added_nowhere_current=novel,later_unique_step=step,
   available_with_current_prefix_and_later=support,marginal_later_vs_prefix=marginal)
sel=dict(all=run(data),full=run([v for v in data if v['all5']]))
assert sel['all']['later_added_nowhere_current']==old['B_only']['S_B']
assert sel['all']['later_added_already_current']==old['both']['S_B']-sum(t['picked'] and t['next']=='Y' for t in data)
out=dict(result=sel,source=used,reserve=hfile(R/'checks/reserve-rows.json'),plan=hfile(A/'ORDER.md'),program=hfile(Path(__file__)),enumerated=len(data),reused_B_only=old['B_only'])
write('checks/order.json',out)
print(canon(sel))

