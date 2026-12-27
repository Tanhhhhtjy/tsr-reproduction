"""Finite archive accounting. No learning from the development labels."""
from base import *
@functools.lru_cache(None)
def exact(a,b):
 assert a>=0 and b>=0
 n=a+b
 num=min(2**n,2*sum(math.comb(n,j) for j in range(min(a,b)+1)))
 return num,2**n
def table(a,b):
 num,den=exact(a,b)
 return dict(w=a,l=b,net=a-b,p=num/den,meets=a>b and 20*num<=den)
def targets(z):
 return dict(H=z['votes'].startswith('Y'),T=z['T']=='Y')
def classify(deck,relative):
 n=len(deck);mutable=free=r1=c1=other=origin=0
 for z in deck:
  ok=targets(z)[relative];origin+=int(ok)
  spot=z['votes'].find('Y')
  if spot<0:continue
  n0=spot>0
  if n0:free+=1;r1+=int(ok)
  if len(z['ids'])>1:
   mutable+=1;c1+=int(ok)
  other+=int(not ok)
 allhits=sum('Y'in z['votes'] for z in deck)
 return dict(fixed_hits=allhits,mutable=mutable,rec=free,rec_pos=r1,mutable_pos=c1,old=origin,high_w=other,high_l=origin-allhits+other,n=n)
def worst(z,a,b):
 # Spend B first, on distinct recoverable topics shared with the comparator where possible.
 # A can remove any other mutable hit, including remaining recoveries.
 b0=min(b,z['rec']);b1=min(b0,z['rec_pos'])
 q=min(a,z['mutable']-b0);q1=min(q,z['mutable_pos']-b1)
 drop=q+b0;lost=q1+b1
 w=z['high_w']-(drop-lost);l=z['high_l']+lost
 assert w-l==z['fixed_hits']-drop-z['old']
 return dict(**table(w,l),loss_of_certificates=drop,minimum=z['fixed_hits']-drop)
def safe_grid(z,a,b):
 return all(worst(t,a,b)['meets']for t in z.values())
def maps(rows):return {x:classify(rows,x)for x in ('H','T')}
def choose(v,bits):
 if not v:return None
 if len(v)==1:return v[0]
 return next((item for item in v if bits[item]),v[0])
def evaluate(rows,bits,detailed=False):
 needed={x for v in rows if len(v['ids'])>1 for x in v['ids']}
 assert type(bits)==dict and set(bits)==needed and all(type(i)is bool for i in bits.values())
 pairs={j:{k:[0,0]for k in ('H','T')}for j in ('low','high')}
 flags=collections.Counter();inputs=[];miss=block=bad_before=marked=0
 for r in rows:
  v=r['ids'];c=r['votes'];got=choose(v,bits)
  outcome=c[v.index(got)]if got else '-'
  flags[outcome]+=1
  pos=c.find('Y')
  if pos!=-1 and len(v)>1:
   a=not bits[v[pos]]
   b=sum(bits[t]for t in v[:pos])
   miss+=a;block+=b;bad_before+=int(b>0);marked+=int(a or b)
  if detailed:inputs.append(dict(unit=r['unit'],picked=got,quality=outcome))
  for m in pairs:
   yes=outcome=='Y' or (m=='high' and outcome=='?')
   for k,before in targets(r).items():
    if yes!=before:pairs[m][k][int(before)]+=1
 assert flags['Y']>=sum('Y'in u['votes'] for u in rows)-marked
 summary={k:{v:table(*p)for v,p in z.items()}for k,z in pairs.items()}
 ok={k:all(t['meets'] for t in z.values())for k,z in summary.items()}
 assert not(ok['low']and not ok['high'])
 route='INDEPENDENT_REVIEW_ONLY'if ok['low'] else 'UNRESOLVED' if ok['high'] else 'NO_ARCHIVE_SUPPORT'
 return dict(route=route,flags=dict(flags),known_approved=flags['Y'],unknown=flags['?'],ceiling=flags['Y']+flags['?'],A=miss,B=block,blocked_topics=bad_before,affected=marked,comparison=summary,rows=inputs)

