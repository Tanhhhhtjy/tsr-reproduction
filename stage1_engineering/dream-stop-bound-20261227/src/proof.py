"""Toy finite distribution certificates, all probabilities strictly positive and normalized."""
from pathlib import Path
import sys,math,itertools,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
from fractions import Fraction as F
# 0 stops, 1 takes excess, 2 and 3 are two other words.
def base(h):
 w=[3+(sum(h)+k*(len(h)+1))%11 for k in range(4)]
 return tuple(F(x,sum(w))for x in w)
start=(0,1,3)
def transform(p,d=1,flavor='fixed'):
 assert len(p)==4 and sum(p)==1 and min(p)>0
 a=p[0]
 q=a*a if flavor=='square'else a/(2**(10*d))
 v=(q,p[1]+a-q,p[2],p[3])
 assert sum(v)==1 and min(v)>0
 return v
def law(limit,shape):
 stack=[((),F(1))]
 book={}
 while stack:
  suffix,m=stack.pop();prefix=start+suffix
  if len(suffix)==limit or (suffix and suffix[-1]==0):
   book[suffix]=m;continue
  for x,p in enumerate(shape(prefix)):stack.append((suffix+(x,),m*p))
 assert sum(book.values())==1 and len(book)==(3**(limit+1)-1)//2
 return book
def mass(y,fn):
 z=F(1)
 for j,t in enumerate(y):z*=fn(start+y[:j])[t]
 return z
def run():
 data={};m=0
 # Causal prefixes form two edges with one shared item.
 bodies=[(2,), (3,2), (2,3,3)]
 sequences=[a+(0,1,0)for a in bodies]
 depth={start+seq[:-1]:k for k,seq in enumerate(sequences)}
 for s in [0,1,2,4,6]:
  def agent(h,kind):
   a=base(h)
   if kind=='early':return transform(a,s)if h==start else a
   if h not in depth:return a
   d=dict(regular=depth[h],reverse=2-depth[h],constant=1,square=1)[kind]
   return transform(a,s*d,kind)
  reports={}
  for kind in ('regular','constant','reverse','square'):
   fn=lambda h:agent(h,kind)
   ratios=[mass(seq,fn)/mass(seq,base)for seq in sequences]
   for j in [0,1]:
    # Ratio taken before multiplication by beta. Compare at exact integer power.
    observed=ratios[j]/ratios[j+1]
    intended={'regular':F(2**(10*s)),'constant':F(1),'reverse':F(1,2**(10*s)),
      'square':base(start+sequences[j][:-1])[0]/base(start+sequences[j+1][:-1])[0]}[kind]
    assert observed==intended
    assert mass(sequences[j][:-2],fn)==mass(sequences[j][:-2],base)
   reports[kind]=[str(x)for x in ratios]
  data[s]=reports
 n=paths=changed=0
 for k in range(1,7):
  ref=law(k,base);paths+=len(ref)
  for kind in ['regular','constant','reverse','square']:
   assert ref==law(k,lambda h:agent(h,kind));n+=len(ref)
  res=law(k,lambda h:agent(h,'early'))
  assert ref!=res
  changed+=sum(p!=res[q]for q,p in ref.items())
 assert n==paths*4 and changed>0
 out=dict(arms=['regular','constant','reverse','square'],limits=6,paths=paths,identical_path_counts=n,negative_control_changed=changed,
  exact_target_ratios=data,code=sumfile(Path(__file__)))
 print(put('checks/normalized.json',out),n,changed)
if __name__=='__main__':run()
