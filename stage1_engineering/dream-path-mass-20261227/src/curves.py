"""Compute early-time refined-partition distances by total variation gain at each branch."""
from pathlib import Path
import sys,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
def gain(L):
 x=sum(z[0]for z in L);y=sum(z[1]for z in L)
 return (sum(abs(u-v)for u,v in L)-abs(x-y))/2
def curve(i,row,meta):
 paths=meta['candidates']
 Q=[]
 for arm in ['M1','Mf1']:
  d,h=files('shift')
  fn='raw/'+arm+'/'+i+'.npz'
  with np.load(record(d/fn,h[fn]),allow_pickle=False)as z:
   halves=np.split(z['log'][:,2],[len(paths[0]['suffix'])])
  Q.append([[1.]+list(np.cumprod(np.exp(part[5:-2].astype(float))))for part in halves])
 edges=defaultdict(dict);aa=defaultdict(list)
 for j,v in enumerate(paths):
  w=v['suffix'][5:-2]
  for k,t in enumerate(w[:32]):
   pred=tuple(w[:k])
   child=tuple(x[j][k+1]for x in Q)
   assert edges[pred].setdefault(t,child)==child
 for p,children in edges.items():
  a,b=edges[p[:-1]][p[-1]]if p else (1.,1.)
  u=list(children.values());u.append((a-sum(x for x,y in u),b-sum(y for x,y in u)))
  aa[len(p)].append(gain(u))
 tv=list(itertools.accumulate(sum(aa[d])for d in range(32)))
 assert min(tv)>0 and all(b>=a-1e-14 for a,b in zip(tv,tv[1:]))
 for k,name in [(1,'one'),(8,'eight'),(32,'thirtytwo'),(row['shared']+1,'split')]:
  assert abs(tv[k-1]-row['observed'][name])<1e-12
 return tv
def data(ids):
 xx=[rows[i]for i in ids];n=len(xx)
 day=lambda f:round(st.fmean(f(r)for r in xx),9)
 curves=[round(st.fmean(work[i][k]for i in ids),9) for k in range(32)]
 full=day(lambda r:r['observed']['all'])
 series=[[day(lambda r:1-(1-r[s])**k)for s in ['h0','h1','r0','r1']]for k in range(1,8)]
 med=st.median(r['log10_full_min']for r in xx)
 tall=lambda test:sum(test(r)for r in xx)
 return dict(n=n,tv=curves,full=full,med=round(med,3),joint=tall(lambda r:r['log10_full_min']<=-3 and r['observed']['all']>.01),
  up=tall(lambda r:r['change']>0),r_lower=tall(lambda r:r['r_down']),h_lower=tall(lambda r:r['change']>0 and not r['h_up']),sample=series)
rows=dct(R/'checks/paths.json')
l=past('shift','inputs/layouts')
work={i:curve(i,row,l[i])for i,row in rows.items()if row['scope']=='primary'}
out={z:data([i for i in work if z in ('all',rows[i]['source'],rows[i]['vote'])])for z in ['all','M0','Mi','H','R','split']}
tree=write('checks/curves.json',out)
a=(R/'src/template.html').read_text().replace('@@DATA@@',json.dumps(out,ensure_ascii=False,separators=(',',':')))
assert 'https:'not in a and 'http:'not in a
target=R/'index.html'
if target.exists():assert target.read_text()==a
else:
 with target.open('x')as f:f.write(a)
print(write('checks/figures.json',dict(n=len(work),html=sha(target),series=tree,py=sha(Path(__file__)),template=sha(R/'src/template.html'))))
