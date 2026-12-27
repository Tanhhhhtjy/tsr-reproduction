"""Second implementation. Derive the adverse allocation by varying which kind of roots were lost."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from itertools import accumulate
from fractions import Fraction
freeze()
L=E/'dream-peer-20261218';roots[L]='29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9'
pool=old(D,'checks/choices.json')['rows']
prior={x['hash']:x for x in old(Q,'checks/decks.json')}
critic=old(L,'checks/cue-flags.json')
votes=old(F,'run/votes.json')
t=read('checks/binding.json');c=read('checks/budget.json')
frontier=read('checks/bounds.json')
deck=read('checks/decks.json');idx=read('checks/request-index.json')
reach=read('checks/reachable.json')
assert len(deck)==len(pool)==len(prior)==459
def status(key):
 if key is None:return '-'
 if key not in votes:return '?'
 return {('Y','Y'):'Y',('N','N'):'N'}.get(tuple(votes[key]),'U')
flags={};first={};meta=collections.Counter();masks=collections.Counter()
for i,(k,r)in enumerate(sorted(pool.items())):
 hand=r['deck'][7:];extra=r['deck'][:7]
 assert len(hand)==len(extra)==7
 H=[s['id'] for s in hand if s['s']==5];T=[s['id'] for s in extra if s['s']==5]
 at=(T+H+[None])[0];m=prior[digest(k)]['H'];base=deck[i]
 all_H=[s['id']for s in hand if s['id']]
 assert base['unit']==digest(k) and base['T']==status(at)and base['T']!='?'
 if H:
  seq=[H[0]]+sorted(all_H[all_H.index(H[0])+1:]+all_H[:all_H.index(H[0])],key=lambda z:digest('dream-fresh-extra/h/'+k+'/'+z))
 else:seq=[]
 assert len(all_H)==len(seq)==m['n']
 observed=[votes[x].count('Y')for x in seq if x in votes]
 assert m['flags']==observed
 selected=[s for s in seq if s in H]
 assert base['votes']==''.join(status(x)for x in selected)
 assert base['ids']==[digest('veto-candidate/no-order/'+x)for x in selected]
 if len(H)>1:
  assert [idx[v]for v in base['ids']]==selected
 allowed=[critic[x]for x in selected]
 for name in ('explicit','any_cue'):
  if len(H)>1 and allowed[0][name]:first.setdefault(name,collections.Counter())[base['tag']]+=1
  for j,scope in enumerate(('initial','every')):
   if j==1:eligible=next((a+1 for a,v in enumerate(allowed)if not v[name]),len(H))
   else:eligible=len(H)if H and allowed[0][name]else 1
   hit=next((status(x)for x in selected[:eligible]if status(x)in {'Y','?'}),'-')
   assert reach[name+'_'+scope][i]==(hit if not base['votes'].startswith('Y') else '-')
 possible=next((status(x)for x in selected if status(x)in {'Y','?'}),'-')
 assert reach['any_unconditional'][i]==(possible if not base['votes'].startswith('Y')else '-')
 y=[j for j,x in enumerate(selected) if status(x)=='Y']
 if y and len(H)>1:
  meta['A']+=1;meta['B']+=y[0]
  masks.update(status(x)for x in selected[:y[0]])
  assert base['tag']==('protect'if y[0]==0 else 'recover')
assert meta['A']==t['meta']['A'] and meta['B']==t['meta']['B'] and masks==t['meta']['blocks']
assert first==frontier['first_counts']
@functools.lru_cache(None)
def direct(a,b):
 n=a+b
 co=sm=1
 for j in range(min(a,b)):
  co=co*(n-j)//(j+1);sm+=co
 f=min(Fraction(1),Fraction(2*sm,1<<n))
 return dict(w=a,l=b,net=a-b,p=float(f),meets=a>b and f<=Fraction(1,20))
def diff(y,x):return direct(len(y-x),len(x-y))
H={j for j,z in enumerate(deck) if z['votes'].startswith('Y')};T={j for j,z in enumerate(deck)if z['T']=='Y'}
good={j for j,z in enumerate(deck)if 'Y' in z['votes']};keep={j for j in H if len(deck[j]['votes'])>1};recover=good-H
refs=dict(H=H,T=T)
for k,indices in reach.items():
 for side,ok in [('seen','Y'),('optimistic','Y?')]:
  ad={i for i,a in enumerate(indices)if a in ok}
  side0=frontier['limits'][k][side]
  possible=[];certain=[]
  for j in range(len(ad)+1):
   outcomes=[]
   for d in range(len(ad&T)+1):
    if not 0<=j-d<=len(ad-T):continue
    outcomes.append(direct(len(H-T)+j-d,len(T-H)-d)['meets']and direct(j,0)['meets'])
   if any(outcomes):possible.append(j)
   if all(outcomes):certain.append(j)
  assert side0==dict(from_T=len(ad&T),absent_from_T=len(ad-T),best=len(H|ad),vs_H=diff(H|ad,H),vs_T=diff(H|ad,T),possible=len(ad)in possible,min_with_perfect_protection=min(possible,default=None),sufficient_with_perfect_protection=min(certain,default=None))
def extreme(ref,a,b):
 # j killed recoveries, d-j protected losses; j needs at least d-a, never more than R.
 d=min(len(keep)+len(recover),a+min(b,len(recover)))
 j_min=max(0,d-a,d-len(keep));j_max=min(d,len(recover))
 assert j_min<=j_max
 y,k,g,h=cross[ref]
 x=max(min(j,y)+min(d-j,k) for j in range(j_min,j_max+1))
 return dict(**direct(g-d+x,h+x),loss_of_certificates=d,minimum=len(good)-d)
cross={k:(len(recover&v),len(keep&v),len(good-v),len(v-good))for k,v in refs.items()}
boundary={};ncases=0
for a,l in enumerate(c['limits']):
 B=meta['B'];lim={'H':-1,'T':-1,'both':-1}
 assert l['A']==a
 for b in range(B+1):
  ux={j:extreme(j,a,b)['meets']for j in refs}
  ux['both']=all(ux.values())
  for j,v in ux.items():
   if v:lim[j]=b
   assert v==(b<=l['last_B'][j])
  ncases+=1
 assert lim==l['last_B'];boundary[a]=lim['both']
assert ncases==(meta['A']+1)*(meta['B']+1)
for y in list(c['diagonal'].values())+list(c['table'].values())+[c['boundary'][k]for k in ['passes_below','first_failure']]:
 v={j:extreme(j,y['A'],y['B']) for j in refs}
 assert y['vs']==v and y['both']==all(p['meets']for p in v.values())
first_fail=min(max(Fraction(a,meta['A']),Fraction(b+1,meta['B']))for a,b in boundary.items() if b<meta['B'])
assert first_fail==Fraction(*c['boundary']['first_fail'])
info=dict(complete=True,tables=2*ncases,profiles=ncases,rows=len(deck),all_support=len(good),critical=[first_fail.numerator,first_fail.denominator],inputs=pins,script=sha(Path(__file__)),reviewed={k:sha(R/'checks'/(k+'.json'))for k in ('binding','budget','bounds','decks','reachable','request-index')})
print(save('checks/audit.json',info))
print('verified',ncases,2*ncases,first_fail)

