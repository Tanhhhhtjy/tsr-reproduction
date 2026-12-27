"""Project the seven ambiguous opportunities without assuming those off the shortlist all lose."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pin import *
check(P/'analysis'/D.name/'BOUND.md','67d2847f83f293fea9905853229ab9f02cdd77ba6f56cff3788a245cdfedae6a')
summary=read(D/'summary.json')
a=read(check(D/'checks/independent.json','52bb0e311336aae3eedb912112f11d37318cbc0faa921208f59c0cd4651453bf'))
assert a['anchor']==sha(D/'summary.json')
q=read(check(D/'checks/order.json','68781e923758351d62e46f7adc5b0fce88ee89c275c57155ba0bb3bcf149880a'))['rows']
v=source('v','checks/linked');r=source('v','checks/recovered')
out={}
for name in ['all','uncut']:
 paths={0:[F(0),F(0)]}
 fixed=[F(0),F(0)];lo=[];hi=[];stats=Counter()
 for k,y in q.items():
  if k not in r or name=='uncut'and not y['uncut']:continue
  sel=v[k];won=r[k];codes={h:b for b,h in sel['ids'].items()}
  # one algorithm uses candidate ranks and the fixed shadow ledger
  ans=lambda j:codes[y['names'][j]]
  order=[ans(j)for j in y['rank']['body']if j not in y['start']]
  grade=lambda n: int(n in won['Y']and 'R'in won['N'])*(2 if n+'>R'not in won['measured']else int(n+'>R'in won['wins']))
  if any(grade(t)==1 for t in 'BH'):continue
  z=[grade(n)for n in order]
  if 1 not in z and 2 not in z:continue
  stats['at_risk']+=1
  assert 1 in z
  s=z[:2];n=len(z);d=min(2,n);assert d>=1
  def p(m):return F(math.comb(n-m,d),math.comb(n,d))
  counts=Counter(z)
  if 1 in s:
   lower=p(counts[1]+counts[2]);upper=p(counts[1])
   stats['assured']+=1
  elif 2 not in s:
   lower=p(counts[1]+counts[2])-1;upper=p(counts[1])-1
   stats['blocked']+=1
  else:
   lower=p(counts[1]+counts[2]-s.count(2))-1;upper=p(counts[1])-1
   lo.append(p(counts[1]+counts[2])-lower)
   hi.append(p(counts[1]+1)-upper)
   stats['changeable']+=1
   stats['missing_inside_changeable']+=s.count(2)
  stats['missing_inside']+=s.count(2);stats['missing_outside']+=z[2:].count(2)
  fixed[0]+=lower;fixed[1]+=upper
  # a second direct enumeration uses original vote arrays, every withheld comparison and every random choice
  def status(j):
   x=sel['d']
   if x[j]['single']!='Y' or x['R']['single']!='N':return [False]
   vv=sel['votes'].get(j+'>R')
   if not vv:return [True,False]
   return [all(t in (1,2)for t in vv)]
  combs=list(itertools.combinations(range(n),d))
  weights=defaultdict(list)
  for b in itertools.product(*(status(j)for j in order)):
   ok=any(b[:2]);p0=F(sum(any(b[t] for t in g) for g in combs),len(combs))
   weights[int(ok and 1 not in s)].append(int(ok)-p0)
  units=defaultdict(list)
  for seen,(x,w) in paths.items():
   for change,choices in weights.items():units[seen+change]+=[x+min(choices),w+max(choices)]
  paths={k:[min(t),max(t)]for k,t in units.items()}
 grid=[]
 for i in range(len(lo)+1):
  a,b=fixed[0]+sum(sorted(lo)[:i]),fixed[1]+sum(sorted(hi,reverse=True)[:i])
  assert [a,b]==paths[i]
  grid.append(dict(extra=i,min=float(a),max=float(b),exact_min=str(a),exact_max=str(b)))
 old=summary['tables'][name]['body']['curve'][2]['pair']
 assert grid[-1]['exact_max']==old['difference_max_exact']and grid[0]['exact_min']==old['difference_min_exact']
 out[name]=dict(stats=stats,conditional=grid,always=next((t['extra']for t in grid if t['min']>0),None))
 print(name,stats,[(x['extra'],round(x['min'],3),round(x['max'],3))for x in grid])
print(put('checks/resolve.json',dict(derived=out,script=sha(Path(__file__)),input_bindings=files,verified=True)))
