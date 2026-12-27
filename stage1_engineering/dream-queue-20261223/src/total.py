"""Fixed total of answer inspections. No quality-based ordering within the last round."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from queues import *
from retrace import traces,walk
check(A/'TOTAL.md','7c282c050c0b49f550eabd879359292806d71e4ed312bdada8bf225787eb643d')
d=bag();z=traces();initial=get('checks/metrics.json')['summary']
assert get('checks/recount.json')['result']==sha(R/'checks/metrics.json')
budget=initial['primary']['H']['reads'];target=initial['primary']['H']['dual']
assert budget==1553 and target==311
def frac(x):return dict(ratio=[x.numerator,x.denominator],value=float(x))
def tails(n,p,m,h):
 w={i:comb(p,i)*comb(n-p,m-i)for i in range(max(0,m+p-n),min(p,m)+1)}
 den=comb(n,m)
 assert sum(w.values())==den and sum(k*t for k,t in w.items())*n==den*m*p
 # Complementary draw written as a second count indexed by success slots.
 assert all(Fraction(t,den)==Fraction(comb(m,i)*comb(n-m,p-i),comb(n,p))for i,t in w.items())
 return (h+min(w),h+Fraction(m*p,n),h+max(w),Fraction(sum(t for i,t in w.items()if h+i>target),den))
def pack(index,candidates,positives,slots,used,earlier,whole):
 if not slots:
  assert earlier==whole[0] and used==whole[1]
  a=b=c=earlier;p=int(a>target)
 else:
  assert slots<candidates and used==budget
  a,b,c,p=tails(candidates,positives,slots,earlier)
 return dict(last_partial_wave=index,waiting=candidates,would_pass=positives,places=slots,read=used,
        prior_success=earlier,minimum=a,mean=frac(b),maximum=c,chance_gt_H=frac(p),no_budget_cap=dict(hits=whole[0],reads=whole[1]))
def roundwise(seq):
 records=[walk(v,seq,False)[0]for v in z]
 Q,M=sum(x['dual']for x in records),sum(x['reads']for x in records)
 totals=0;spent=0
 for wave in range(1,8):
  alive=[r for r in records if r['reads']>=wave]
  y=sum(r['reads']==wave and r['dual']for r in alive)
  if spent+len(alive)>budget:
   assert spent<budget
   return pack(wave,len(alive),y,budget-spent,budget,totals,(Q,M))
  totals+=y;spent+=len(alive)
 return pack(0,0,0,0,spent,totals,(Q,M))
def marginal(seq):
 # Rebuild the full curve by direct rank projection for each k. No per-topic walk.
 arr=[(0,0)]
 for k in range(1,8):
  t=count([visit(v,seq[:k],False)for v in d]);arr.append((t['dual'],t['reads']))
 if arr[-1][1]<=budget:return pack(0,0,0,0,arr[-1][1],arr[-1][0],arr[-1])
 ix=max(t for t in range(8)if arr[t][1]<=budget)
 y,c=arr[ix];w,s=arr[ix+1]
 return pack(ix+1,s-c,w-y,budget-c,budget,y,arr[-1])
e=Counter();raw=[];named={}
for seq in scripts():
 c=roundwise(seq);r=marginal(seq)
 assert c==r
 e[c['last_partial_wave']]+=1
 raw.append(c)
 if seq in ('HTHTHTH','THTHTHT'):named[seq[:2]]=c
def pm(q):return Fraction(*q['mean']['ratio'])
def prob(q):return Fraction(*q['chance_gt_H']['ratio'])
row_summary=dict(N=len(raw),last_wave_hist=e,
    beats_in_mean=sum(pm(x)>target for x in raw),beats_even_worst=sum(x['minimum']>target for x in raw),
    can_beat=sum(x['maximum']>target for x in raw),best_lower=max(x['minimum']for x in raw),
    best_mean=frac(max(map(pm,raw))),best_upper=max(x['maximum']for x in raw),max_chance=frac(max(map(prob,raw))),
    full_seven_high=max(x['no_budget_cap']['hits'] for x in raw),min_total=min(x['no_budget_cap']['reads'] for x in raw))
agg=Counter(json.dumps(x,sort_keys=True)for x in raw)
hist=[dict(runs=agg[k],row=json.loads(k))for k in sorted(agg)]
def cases(seq):
 u=Counter()
 for x,doc in zip(d,z):
  main,primary=visit(x,seq,True),visit(x,seq,False)
  s,origin,_=walk(doc,seq,False)
  assert s['dual']==primary[0] and s['reads']==primary[1] and primary[0]>=main[0]
  u['seat_diff']+=primary[-1]-main[-1];u['more_seats']+=primary[-1]>main[-1]
  u['reads']+=primary[1]-main[1];u['affected']+=primary[1]>main[1]
  u['T_reads']+=primary[6]-main[6]
  if main[0]!=primary[0]:
   u['extra']+=1
   u['recover_H_present' if x['H']['first_ok']else'new_T_only']+=1
   u['from_'+origin]+=1
  two=visit(x,seq[:2])
  both=(x['H']['first_ok']==1 or x['T']['first_ok']==1)
  u['two_vs_BH_gain']+=two[0]and not both
  u['two_vs_BH_loss']+=both and not two[0]
  u['two_original']+=both;u['two_now']+=two[0]
  if two[0]and not both:assert x['H']['first_ok']==2 and x['T']['n']==0
  if both and not two[0]:assert x['H']['n']<2
 assert u['two_original']==237 and u['two_now']==238
 a=initial['primary'][seq[:2]];b=initial['sensitivity']['seven_without_H_cap'][seq[:2]]
 assert u['extra']==b['dual']-a['dual']and u['reads']==b['reads']-a['reads']
 assert u['seat_diff']==b['seats']-a['seats'] and u['T_reads']==b['T_actual']-a['T_actual']
 return u
cf={k:cases(s)for k,s in zip(('HT','TH'),('HTHTHTH','THTHTHT'))}
record('checks/global.json',dict(verified=True,file_inputs=used,base_read=budget,base_dual=target,predefined=named,
         envelope=row_summary,backfill=cf,table=hist,code=sha(Path(__file__).resolve())))
print(named,row_summary,cf)

