"""Fixed 32-pair step. Exact feasible groupings only, never consumed as training inputs."""
import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
from layout import block
bind(A/'BOUNDARY.md','6fbb64f4b354575483cfef90460fb04b50a6f9312adc57c48cebc56487d87cce')
loss=lambda z:math.log1p(math.exp(-z))
def possibilities(a,mon):
 sets=range(32)
 # Pre-index groups by included distinguished unit, using each combination once.
 options={i:[]for i in mon}
 for i in sorted(mon):
  rem=[k for k in sets if k!=i and (k>i or k not in mon)]
  for peers in itertools.combinations(rem,3):
   pool=(i,*peers);z=block([a[j]for j in pool])
   on=tuple((j,f)for j,f in zip(pool,z) if j in mon)
   mask=sum(1<<j for j in pool)
   for j,f in on:options[j].append((mask,on))
 assert all(len(k)==4495 for k in options.values())
 feasible={}
 for selection in itertools.product(*[[k for k,n in enumerate(r['counts'])if n]for r in mon.values()]):
  choice=dict(zip(mon.keys(),selection))
  accept={i:[tag for tag,x in pool if all(choice[j]==flag for j,flag in x)]for i,pool in options.items()}
  def extend(used):
   left=[j for j in mon if not(used&(1<<j))]
   if not left:
    rem=[j for j in sets if not used&(1<<j)]
    return [sum(1<<k for k in g)for g in (rem[j:j+4]for j in range(0,len(rem),4))]
   first=min(left,key=lambda c:len(accept[c]))
   for mask in accept[first]:
    if mask&used:continue
    more=extend(mask|used)
    if more is not None:return [mask]+more
   return None
  groups=extend(0)
  if groups is not None:
   assert len(groups)==8 and sum(groups)==2**32-1
   val=math.fsum(loss(r['margin'][choice[i]])for i,r in mon.items())
   feasible[''.join(map(str,selection))]=dict(groups=groups,loss_sum=val)
 return feasible
def main():
 b=read('checks/counterfactual139.json')
 assert h('checks/counterfactual139.json')==read('checks/effect.json')['rows']
 lens=read('checks/lengths.json')['Mf1'];sc=collections.defaultdict(dict)
 for x in b.values():
  i,j=divmod(x['position'],32)
  sc[i][j]=x
 result={}
 for step,row in sorted(sc.items()):
  groupings=possibilities(lens[step*32:step*32+32],dict(sorted(row.items())))
  assert groupings
  result[str(step+1)]=dict(monitored=sorted(row),independent=math.prod(sum(n>0 for n in v['counts'])for v in row.values()),witness=groupings)
 opt=list(result.values());n=len(b)
 low,high=(math.fsum(agg(g['loss_sum'] for g in s['witness'].values())for s in opt)/n for agg in [min,max])
 x=read('checks/effect.json')['results']['all']
 obj=dict(sum_independent=sum(j['independent'] for j in opt),sum_possible=sum(len(j['witness'])for j in opt),
   selected_counts=dict(collections.Counter(len(q)for q in sc.values())),n=len(b),steps=len(sc),min_loss=low,max_loss=high,
   min_sharp=abs(low-x['loss_per_row_min_averaged'])<1e-14,max_sharp=abs(high-x['loss_per_row_max_averaged'])<1e-14,
   certificates=out('checks/joint-certificates.json',result),plan=h(A/'BOUNDARY.md'),source=h(Path(__file__)))
 print(out('checks/joint.json',obj));print(obj)
if __name__=='__main__':main()
