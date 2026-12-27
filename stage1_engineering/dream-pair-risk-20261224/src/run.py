"""Read only the fixed single-response grades and directions; no model or prompt text."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from itertools import product
from math import ceil
import json,sys,os,hashlib
import numpy as np
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12)
R=Path(__file__).resolve().parents[1]
P=R.parents[1]
D=R.parent/'dream-roles-20261222'
A=P/'analysis'/R.name
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(name,x):
 b=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
 p=R/name
 if p.is_file():assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return sha(p)
def bound(p,d):
 assert sha(p)==d
 return str(p.relative_to(P)),d
pins=dict((bound(A/'DECISION.md','24e4d0910e4d1fbb35b0561acb9943b41431e6df63ec140b0c57fc42253dc5ef'),
           bound(D/'checks/linked.json','d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12'),
           bound(D/'checks/vote-audit.json','911dfd8abfe58e82ce32a7443228ffa9c4990b52ea8f40202b458b9db60a6723')))
assert json.loads((D/'checks/vote-audit.json').read_bytes())['verified']
data=json.loads((D/'checks/linked.json').read_bytes())
assert len(data)==139
def direction(v):
 assert len(v)==2 and all(t in [-2,-1,0,1,2,None] for t in v)
 return 'reverse' if all(x in (-1,-2) for x in v) else 'forward' if all(x in (1,2) for x in v) else 'open'
def one(r,s):
 a,b=r['d'][s],r['d']['R']
 assert a['s']==5 and b['s']<5 and r['ids'][s]!=r['ids']['R']
 return dict(pos=a['vote'],neg=b['vote'],y=direction(r['votes'][s+'>R']),origin=r['origin'],keep=r['keep'],
             small=int(b['s']),longer=int(np.sign(a['L']-b['L'])))
groups={s:[one(data[i],s) for i in sorted(data,key=int)]for s in 'HB'}
table=('reverse','forward','open')
seq={'pos':'YUN','neg':'NUY'}
def codes(t,k):return tuple(seq[k].index(a)for a in t[k])
def count(y):return {t:sum(r['y']==t for r in y)for t in table}
def number(n):return dict(n=n.numerator,d=n.denominator,value=float(n))
def auc(rows,within=False,flip=None,criterion=None):
 def match(u,v):return (u['origin'],u['small'],u['longer'])==(v['origin'],v['small'],v['longer'])
 pairs=[(u,v)for u in rows if u['y']=='reverse' for v in rows if v['y']=='forward'if not within or match(u,v)]
 out={'pairs':len(pairs)}
 if not pairs:return out
 for k in seq:
  def values(t):return codes(t,k) if flip is None else [codes(t,k)[flip]]
  z=Counter((a>b)-(a<b)for x,y in pairs for a in values(x)for b in values(y))
  out[k]=dict(stronger=z[1],tie=z[0],weaker=z[-1],auc=number(F(2*z[1]+z[0],2*sum(z.values()))))
 a=out['pos']['auc'];b=out['neg']['auc']
 out['neg_minus_pos']=number(F(b['n'],b['d'])-F(a['n'],a['d']))
 return out
def boot(rows,ix):
 # compress each bootstrap sample to three ordered vote counts in each outcome
 def byclass(c,k):
  return np.array([[codes(r,k).count(v) if r['y']==c else 0 for v in range(3)] for r in rows],dtype='int32')
 mats={k:np.hstack([byclass(t,k)for t in table[:2]])for k in seq}
 arrays={k:[]for k in seq}
 for i in range(0,len(ix),2000):
  for k in seq:
   m=mats[k][ix[i:i+2000]].sum(axis=1)
   a,b=m[:,:3],m[:,3:]
   num=(a*(2*b.cumsum(axis=1)-b)).sum(axis=1);den=2*a.sum(axis=1)*b.sum(axis=1)
   assert (den>0).all()
   arrays[k].extend((num/den).tolist())
 arrays['neg_minus_pos']=(np.array(arrays['neg'])-np.array(arrays['pos'])).tolist()
 def quant(x):
  v=sorted(x)
  return [v[ceil(len(v)*a/40)-1] for a in (1,20,39)]
 return {k:quant(t) for k,t in arrays.items()}
def exact(rows,k):
 # Integrate over the actual disagreements, not over Monte Carlo orderings.
 binary=[j for j,r in enumerate(rows)if len(set(r[k]))>1]
 assert len(binary)<=15
 labels0=[codes(r,k)[0]for r in rows]
 freq=Counter()
 for z in product((0,1),repeat=len(binary)):
  labels=labels0.copy()
  for j,bit in zip(binary,z):labels[j]=codes(rows[j],k)[bit]
  freq[tuple(sum(row['y']==t and g==v for row,g in zip(rows,labels))for v in (2,1,0)for t in table)]+=1
 denom=1<<len(binary)
 assert sum(freq.values())==denom
 # For each level distribute the total over ranks using an exact difference array.
 diff=[[F(0)for t in table]for j in range(len(rows)+1)]
 for values,times in freq.items():
  start=0
  for j in (0,3,6):
   bin=values[j:j+3];n=sum(bin)
   if n:
    for q in range(3):
     w=F(times*bin[q],denom*n)
     diff[start][q]+=w;diff[start+n][q]-=w
    start+=n
  assert start==len(rows)
 cum=[F(0)]*3;prob=cum.copy();out={}
 for j,v in enumerate(diff[:-1],1):
  prob=[x+y for x,y in zip(prob,v)]
  assert sum(prob)==1
  cum=[x+y for x,y in zip(cum,prob)]
  out[j]={t:number(x) for t,x in zip(table,cum)}
 assert list(count(rows).values())==cum and sum(freq.values())==denom
 return dict(unequal=len(binary),worlds=denom,rank=out)
def singles(rows):
 cuts={}
 for k in seq:
  cuts[k]={}
  for v in seq[k]:
   o={t:sum(r[k].count(v)for r in rows if r['y']==t)/2 for t in table}
   cuts[k][v]=dict(**o,n=sum(o.values()))
 return cuts
def details(rows):
 out={}
 for row in rows:
  v=' / '.join(row[t]if row[t] in ('YY','NN')else 'other'for t in ('pos','neg'))
  if v not in out:out[v]=dict.fromkeys(table,0)
  out[v][row['y']]+=1
 return out
def plan(rows,ix):
 frames={'all':rows,'dedup':[r for r in rows if r['keep']]}
 for x in ('origin','longer','small'):
  for tag in sorted({r[x] for r in rows}):
   frames[x+'='+str(tag)]=[r for r in rows if r[x]==tag]
 parts={k:dict(count=count(f),auc=auc(f),alerts=singles(f))for k,f in frames.items()}
 cost={k:exact(rows,k) for k in seq}
 n=14
 point={k:cost[k]['rank'][n] for k in seq}
 point['random']={k:number(F(n*v,len(rows)))for k,v in count(rows).items()}
 return dict(total=count(rows),by_single=singles(rows),agreement=details(rows),base=parts['all']['auc'],
             same_origin_grade_length_sign=auc(rows,True),segments=parts,one_team=[auc(rows,flip=j)for j in (0,1)],ci=boot(rows,ix),
             budget=n,at_budget=point),cost
def transitions():
 l=groups['H'];r=groups['B'];assert [v['neg']for v in l]==[v['neg']for v in r]
 common=[];swaps=[];cells={}
 for a,b in zip(l,r):
  t=(a['y'],b['y']);key=' to '.join(t)
  if key not in cells:cells[key]=[]
  cells[key].append((a,b))
  if t[0]==t[1]and t[0]!='open':common.append((a,b))
  if set(t)==set(table[:2]):swaps.append((a,b) if a['y']=='reverse' else (b,a))
 def delta(k):
  z=Counter((x>y)-(x<y) for u,v in swaps for x in codes(u,k)for y in codes(v,k)) if k=='pos' else Counter({0:4*len(swaps)})
  return dict(better=z[1]/4,equal=z[0]/4,worse=z[-1]/4)
 return dict(cells={k:dict(n=len(z),H=singles([a for a,b in z]),B=singles([b for a,b in z]))for k,z in cells.items()},
             stable={k:auc([r[k=='B']for r in common])for k in 'HB'},crossed=len(swaps),changed={k:delta(k)for k in seq})
def main():
 ix=np.random.Generator(np.random.PCG64(20261224)).integers(139,size=(50000,139),dtype=np.int32)
 res={};curves={}
 for k,rows in groups.items():
  res[k],curves[k]=plan(rows,ix)
  print(k,res[k]['total'],res[k]['ci'])
  print('same cells',res[k]['same_origin_grade_length_sign'])
  print(res[k]['by_single'])
  print({q:[round(v['value'],2)for v in row.values()]for q,row in res[k]['at_budget'].items()})
 z=transitions()
 print(z['crossed'],z['changed'])
 check=save('checks/coded.json',groups)
 cm=save('checks/cost.json',curves)
 y=dict(pins=pins,order='numeric key',n=139,replicates=len(ix),seed=20261224,ix_sha256=hashlib.sha256(ix.tobytes()).hexdigest(),
        comparisons=res,transitions=z,rows_sha=check,curves_sha=cm)
 print('summary',save('summary.json',y))
if __name__=='__main__':main()
