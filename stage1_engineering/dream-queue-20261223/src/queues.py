"""First-success ranks. No missing ticket is interpreted as a rejection."""
from itertools import product,accumulate
from collections import Counter,defaultdict
from math import comb
from fractions import Fraction
quantum=128
def visit(d,script,matched=True,solo=False):
 cap=min(len(script),d['H']['n']if matched else 7)
 assert cap<=7
 # Map each queue position to its place on the combined horizon before opening any outcomes.
 orders={'H':[],'T':[]}
 for c in script[:cap]:
  if len(orders[c])==d[c]['n']:
   if solo:break
   c='H'if c=='T'else'T'
   if len(orders[c])==d[c]['n']:break
  orders[c].append(1+sum(map(len,orders.values())))
 first=99
 for c,lst in orders.items():
  j=d[c]['first_ok']
  if j and j<=len(lst):first=min(first,lst[j-1])
 total=sum(map(len,orders.values()));spent=min(total,first)
 if matched and not solo:assert total==cap
 ambiguous=[];t_seen=0
 for c,lst in orders.items():
  for k,pos in enumerate(lst):
   if pos>spent:break
   if c=='T':t_seen+=1
   x=d[c]['flags'][k]
   assert (x==2)==(pos==first)
   if x==1:ambiguous.append(pos)
 # Exact expected copies of one-vote scans. Prior disagreement halves survival.
 pp=quantum>>len(ambiguous);y=first!=99
 q=sum(quantum>>sum(it<step for it in ambiguous)for step in range(1,spent+1))
 return (int(y),spent,pp*int(y),quantum-pp,pp*int(not y),q,t_seen,total)
def interval(tallies):
 # Exact equal-stratum-size bootstrap, quantiles in questions.
 mass=[1];offset=0
 for kind,d in sorted(tallies.items()):
  low,neutral,high=d[-1],d[0],d[1]
  for _ in range(sum(d.values())):
   tmp=[0]*(len(mass)+2)
   for k,a in enumerate(mass):
    if a:
     tmp[k]+=low*a;tmp[k+1]+=neutral*a;tmp[k+2]+=high*a
   mass=tmp;offset+=1
 den=sum(mass);assert den==prod_int(sum(d.values())**sum(d.values())for d in tallies.values())
 return [next(t-offset for t,a in enumerate(accumulate(mass))if 40*a>=p*den)for p in (1,39)]
def prod_int(vs):
 a=1
 for v in vs:a*=v
 return a
def count(vs):
 sums=list(map(sum,zip(*vs)))
 assert sums[2]+sums[3]+sums[4]==quantum*len(vs)
 return dict(n=len(vs),dual=sums[0],reads=sums[1],single_agree_128=sums[2],single_unconfirmed_128=sums[3],single_none_128=sums[4],single_reads_128=sums[5],
           T_actual=sums[6],seats=sums[7])
def matched_stats(docs,orig,new,ci):
 counts=Counter();hist=defaultdict(Counter)
 for d,a,b in zip(docs,orig,new,strict=True):
  gain=b[0]-a[0];hist[d['kind']][gain]+=1
  counts[['both_miss','lose','gain','both_hit'][a[0]+b[0]*2]]+=1
  if a[0]==b[0]==1:
   counts['earlier' if b[1]<a[1] else 'later' if b[1]>a[1] else 'same']+=1
  if gain==1:
   counts['gain_H_elsewhere' if d['H']['first_ok'] else 'gain_T_only']+=1
  if gain==-1:
   counts['loss_T_elsewhere' if d['T']['first_ok'] else 'loss_H_only']+=1
  counts['change_reads']+=b[1]-a[1]
  counts['change_single_128']+=b[2]-a[2]
 gain=counts['gain'];loss=counts['lose'];nn=loss+gain
 out={k:counts[k]for k in ['both_miss','both_hit','gain','lose','earlier','same','later','gain_T_only','gain_H_elsewhere','loss_T_elsewhere','loss_H_only','change_reads','change_single_128']}
 out['net']=gain-loss
 out['paired_p_two_sided']=min(1.,2*sum(comb(nn,k)for k in range(min(gain,loss)+1))/(1<<nn))
 out['by_kind']={k:[v[1],v[0],v[-1]]for k,v in hist.items()}
 if ci:
  lo,hi=interval(hist)
  out.update(dict(ci95_net=[lo,hi],supported=gain>loss and lo>0 and counts['change_reads']<=0))
 return out
def scripts():return [''.join(z)for z in product('HT',repeat=7)]

