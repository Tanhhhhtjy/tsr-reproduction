from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decision import *
freeze()
binding=read('checks/binding.json')
assert binding['rows']==sha(R/'checks/decks.json') and binding['blind']==sha(R/'checks/request-index.json')
r=read('checks/decks.json');y=binding['meta'];ma=y['A'];mb=y['B']
z=maps(r)
print(z)
def profile(a,b):
 s={k:worst(t,a,b)for k,t in z.items()}
 return dict(A=a,B=b,vs=s,both=all(t['meets']for t in s.values()))
grid=[];prefix=collections.Counter()
for v in r:
 spot=v['votes'].find('Y')
 if spot>=1:prefix[spot]+=1
for a in range(ma+1):
 line=[profile(a,b)for b in range(mb+1)]
 end={}
 for k in ['H','T','both']:
  yes=[u[k]if k=='both'else u['vs'][k]['meets']for u in line]
  assert sorted(yes,reverse=True)==yes
  end[k]=sum(yes)-1
 assert min(end['H'],end['T'])==end['both']
 grid.append(dict(A=a,last_B=end))
assert all(grid[j]['last_B']['both']>=grid[j+1]['last_B']['both']for j in range(ma))
def scale(t,a):return t*a//100
diag={p:profile(scale(p,ma),scale(p,mb))for p in range(101)}
last=max(p for p in diag if diag[p]['both'])
boundary=None
rates=sorted({(j,d)for d in (ma,mb)for j in range(d+1)},key=lambda x:x[0]/x[1])
for idx,(p,q)in enumerate(rates):
 if not profile(p*ma//q,p*mb//q)['both']:
  a0,b0=rates[idx-1];assert p*b0>q*a0
  boundary=dict(first_fail=[p,q],passes_below=profile(a0*ma//b0,a0*mb//b0),first_failure=profile(p*ma//q,p*mb//q))
  break
summary={f'{a}/{b}':profile(scale(a,ma),scale(b,mb))for a in range(0,31,5)for b in range(0,31,5)}
data=dict(views=z,meta=y,blocks=prefix,limits=grid,table=summary,diagonal=diag,last_integer=last,boundary=boundary)
print('boundaries',last,boundary)
for k in [0,5,10,12,13,14,15,20,25,30]:
 print(k,diag[k]['A'],diag[k]['B'],diag[k]['vs']['H']['minimum'],[(v['w'],v['l'],round(v['p'],5)) for v in diag[k]['vs'].values()],diag[k]['both'])
print('isolated',grid[0],max(g['A'] for g in grid if g['last_B']['both']>=0),prefix)
print(save('checks/budget.json',data))

