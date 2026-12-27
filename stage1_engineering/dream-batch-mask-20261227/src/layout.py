"""Exact comparison of masks and blockwise partner distributions from lengths only."""
import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
import numpy as np
D=math.comb(31,3)
combs=np.asarray(list(itertools.combinations(range(32),4)),dtype=np.int16)
assert len(combs)==35960 and D==4495
# 0 = both endings kept, 1 = first chosen tail dropped, 2 = rejected tail dropped, 3 = both.
def block(row):
 width=max(p for p,h,r in row)+max(max(h,r)for p,h,r in row)
 length=max(p+max(h,r)for p,h,r in row)
 assert width>=length
 if width==length:return [0]*len(row)
 return [int(p+h==length)+2*int(p+r==length)for p,h,r in row]
def regroup(a,size,by_rank=False):
 assert len(a)==32
 b=[None]*32;tagids=[]
 for k in range(32//size):
  ids=list(range(k,32,8))if by_rank else list(range(k*size,(k+1)*size))
  v=block([a[t]for t in ids])
  for j,y in zip(ids,v,strict=True):assert b[j]is None;b[j]=y
  tagids.append(any(v))
 return b,sum(tagids)
def u4(a):
 # exact marginal over all partner triples, without a random seed
 p,h,r=np.asarray(a,dtype=np.int16).T
 longest=p+np.maximum(h,r);t=longest[combs].max(axis=1)
 cap=p[combs].max(axis=1)+np.maximum(h,r)[combs].max(axis=1)
 split=(cap>t)
 assert not (cap<t).any()
 target=(p+h)[combs]==t[:,None];other=(p+r)[combs]==t[:,None]
 gap=(target.astype(np.int8)+2*other.astype(np.int8))*split[:,None]
 hist=np.bincount((4*combs+gap).ravel(),minlength=128).reshape(32,4)
 assert (hist.sum(axis=1)==D).all()
 assert int(split.sum())==int((gap.max(axis=1)>0).sum())
 return hist.tolist(),int(split.sum())
def stat(sum4,batches,reduced,den):
 n,a,b,c=[int(t)for t in sum4]
 assert (n+a+b+c)%den==0
 return dict(pairs=(n+a+b+c)//den,den=den,batches=batches,
  affected_batches_num=reduced,affected_batches=reduced/den,
  histogram=[n,a,b,c],pairs_affected_num=a+b+c,affected_pairs=(a+b+c)/den,
  chosen=(a+c)/den,rejected=(b+c)/den,both=c/den,
  removed=(a+b+2*c)/den,frac=(a+b+c)/(n+a+b+c))
def summary(rows):
 out={}
 for name in ['single','four','rank','random4']:
  den=D if name=='random4'else 1
  q=[z[name][0]for z in rows]
  grp=np.asarray(q,dtype=np.int64)
  hist=grp.sum(axis=(0,1))if den==D else np.bincount(grp.flatten(),minlength=4)
  out[name]=stat(hist,len(rows)*(32 if name=='single'else 8),sum(z[name][1]for z in rows),den)
 return out
def main():
 refs=read('checks/inputs.json')
 assert h(R/'checks/lengths.json')==refs['rows']
 assert refs['bindings'][str((A/'DECISION.md').relative_to(P))]==dec
 g=read('checks/lengths.json')
 blocks={}
 for phase,vs in g.items():
  out0=[]
  for j in range(0,len(vs),32):
   q=vs[j:j+32]
   v1=regroup(q,1);v4=regroup(q,4);ur=u4(q);rank=regroup(q,4,True)
   assert not any(v1[0])
   for k in range(32):assert ur[0][k][v4[0][k]]>0 and ur[0][k][rank[0][k]]>0
   out0.append(dict(single=v1,four=v4,rank=rank,random4=ur))
  blocks[phase]=out0
 sums={k:summary(z)for k,z in blocks.items()}
 sums['total']=summary(sum(blocks.values(),[]))
 assert sums['total']['single']['pairs']==12736 and sums['total']['four']['batches']==3184
 tally=dict(C_exact=len(combs),partners=D,partitions_with_coverage='marginal only',full_steps=398,groups_enumerated=398*len(combs),
  original_inputs=h('checks/inputs.json'),blocks=out('checks/blocks.json',blocks),tables=sums,program=h(Path(__file__)))
 print(out('checks/masks.json',tally))
 for k,b in sums.items():print(k,b['four'],b['rank']['affected_pairs'],b['random4']['affected_pairs'])
if __name__=='__main__':main()
