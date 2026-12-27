"""Exact distribution over uniform perfect matches, without reusing any item."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
def count(y):
 # Scan lowest to highest score. Open a new vertex or close one of the pending earlier ones.
 n=len(y);state={(0,0,0):1}
 for j,new in enumerate(y):
  update=defaultdict(int);tail=n-j-1
  for (a,b,k),v in state.items():
   if a+b<tail:update[a+(not new),b+new,k]+=v
   if a:update[a-1,b,k+new]+=v*a
   if b:update[a,b-1,k+new-1]+=v*b
  state=update
 assert all(a==b==0 for a,b,k in state)
 return Counter({k:v for (a,b,k),v in state.items()})
def direct(y):
 if not y:return Counter({0:1})
 out=Counter()
 for j in range(1,len(y)):
  for x,v in direct(y[1:j]+y[j+1:]).items():out[x+y[j]-y[0]]+=v
 return out
def convolve(a,b):
 out=Counter()
 for x,v in a.items():
  for j,w in b.items():out[x+j]+=v*w
 return out
def get(k,width,M,T,emp):
 p=M['metadata'];strata=defaultdict(list)
 for c in M['pairs']:
  for i in c:strata[p[i]['kind'],p[i]['m']].append(i)
 merged=Counter({0:1});expected=F();gap=F();n=0;short=0;maxgap=F()
 for gr,xx in strata.items():
  rank=lambda i:hashlib.sha256(('TSR|topic|20261227|'+i).encode()).hexdigest()
  y=sorted(xx,key=lambda i:(F(p[i]['length']),rank(i)))
  w=width or len(y)
  for j in range(0,len(y),w):
   group=y[j:j+w];n+=len(group)//2;short+=1
   assert len(group)%2==0 and len({p[i]['score']for i in group})==len(group)
   s=sorted(group,key=lambda i:F(p[i]['score']));b=[int(T[i]['y'])for i in s]
   hist=count(b)
   if len(b)<=8:assert hist==direct(b)
   assert sum(hist.values())==math.prod(range(1,len(b),2))
   a=F(sum(b[j]-b[i] for i,j in itertools.combinations(range(len(b)),2)),len(b)-1)
   assert a==F(sum(i*v for i,v in hist.items()),sum(hist.values()))
   expected+=a
   distances=[abs(F(p[u]['length'])-F(p[v]['length']))for u,v in itertools.combinations(group,2)]
   gap+=sum(distances)/(len(group)-1);maxgap=max(maxgap,max(distances))
   merged=convolve(merged,hist)
 total=sum(merged.values());pos=sum(v for k,v in merged.items()if k>0)
 nt=sum(v for k,v in merged.items()if k<0)
 prob=lambda func:float(F(sum(v for k,v in merged.items()if func(k)),total))
 def quant(num):
  c=0
  for k in sorted(merged):
   c+=merged[k]
   if c*40>=num*total:return k
 assert F(sum(k*v for k,v in merged.items()),total)==expected
 if width==2:assert merged==Counter({emp:1})
 return dict(width=width or 'all',groups=short,n=n,count=str(total),mean=float(expected),mean_abs_chars=float(gap/n),max_abs_chars=float(maxgap),
  interval=[quant(1),quant(39)],min=min(merged),max=max(merged),neg=float(F(nt,total)),zero=float(F(merged[0],total)),positive=float(F(pos,total)),
  le_emp=prob(lambda i:i<=emp),ge_emp=prob(lambda i:i>=emp),dist={str(k):str(v)for k,v in sorted(merged.items())})
if __name__=='__main__':
 h=dct(R/'checks/matched.json');e=dct(R/'checks/endpoints.json')
 t=dct(R/'summary.json');prev=dct(R/'checks/stress.json')
 sets=0
 for n in (2,4,6,8):
  for v in itertools.product((0,1),repeat=n):
   assert count(v)==direct(v);sets+=1
 out={}
 for key in h:
  emp=t['samples'][key]['main']['count']['y']['extra']
  tables=[get(key,w,h[key],e[key],emp)for w in (2,4,8,0)]
  assert abs(tables[-1]['mean']-prev['all_contrasts'][key][0]['weighted_count'])<1e-9
  out[key]=tables
  for a in tables: print(key,*[a[k]for k in ('width','mean','interval','mean_abs_chars','neg','positive','le_emp','ge_emp')])
 print(write('checks/grouping.json',dict(data=out,code=sha(Path(__file__)),cases=sets,pre=sha(G/'GROUPING.md'),inputs={k:sha(R/k)for k in ('checks/matched.json','checks/endpoints.json','summary.json','checks/stress.json')})))
