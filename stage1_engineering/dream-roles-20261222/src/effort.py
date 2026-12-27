"""Optimistic certificates for the sign of mix minus current at a fixed seven slots. Only metadata."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from budget import evaluate,N
import numpy as np
assert get('checks/budget-audit.json')['verified']
def worlds(x,case):
 return np.array([r[3]for r in evaluate(x['input'],x['unknown'],set(x['positive']),range(x['masks']))[case=='paid']],dtype=np.int64)
def row_cost(vector,n):
 # A digit 0/1 fixes an unresolved edge's outcome, 2 leaves it unknown.
 base=vector.reshape([2]*n)
 a=np.stack((base,-base),axis=0)
 for j in range(n):
  a=np.concatenate((a,np.min(a,axis=j+1,keepdims=True)),axis=j+1)
 out=a.reshape((2,-1))
 costs=np.zeros(1,dtype=np.int32)
 for j in range(n):costs=np.concatenate((costs+1,costs+1,costs))
 assert len(costs)==3**n
 w={}
 for i in range(n+1):
  where=np.flatnonzero(costs==i)
  w[i]=[(int(out[t,where].max()),int(where[out[t,where].argmax()]))for t in (0,1)]
 return w
def code(q,n):
 mask=0;pat=0
 for j in range(n):
  u=q%3;q//=3
  if u!=2:mask+=1<<j
  if u==1:pat+=1<<j
 assert not q
 return mask,pat
def run(rows,case):
 opts={};full={}
 for key,v in rows.items():
  full[key]=worlds(v,case);opts[key]=row_cost(full[key],len(v['unknown']))
 result={}
 for t,tag in enumerate(['favour_mix','favour_current']):
  dp={0:(0,())}
  for i,c in opts.items():
   nxt={}
   for spent,(x,prev)in dp.items():
    for k,a in c.items():
     gain,number=a[t];v=spent+k
     if v not in nxt or nxt[v][0]<x+gain:nxt[v]=x+gain,prev+(number,)
   dp=nxt
  assert list(sorted(dp))==list(range(205))
  assert all(dp[j][0]<=dp[j+1][0]for j in range(204))
  k=next((x for x in sorted(dp)if dp[x][0]>0),None)
  witnesses={};p=0
  if k is not None:
   for (item,r),asc in zip(rows.items(),dp[k][1]):
    mask,values=code(asc,len(r['unknown']))
    p+=min((1-2*t)*int(v)for j,v in enumerate(full[item])if j&mask==values)
    if mask:witnesses[item]={edge:bool(values>>j&1)for j,edge in enumerate(r['unknown'])if mask>>j&1}
   assert p==dp[k][0] and sum(len(z)for z in witnesses.values())==k
  result[tag]=dict(min_missing_edges=k,min_ballots=2*k if k!=None else None,
    prev=dp[k-1][0]if k else None,guaranteed=p if k!=None else None,topics=len(witnesses),witness=witnesses,
    guaranteed_units_by_budget=[dp[a][0]for a in sorted(dp)])
 return result
def main():
 rows=get('checks/budget-rows.json');out={};summary=get('checks/budget.json')
 for key in ['fixed','paid']:
  result=run(rows,key)
  a=result['favour_mix']['guaranteed_units_by_budget'];b=result['favour_current']['guaranteed_units_by_budget']
  assert a[0]==-b[-1]==summary['all'][key]['lower']['mix_h']
  assert a[-1]==-b[0]==summary['all'][key]['upper']['mix_h']
  for side,data in result.items():
   print(key,side,{k:v for k,v in data.items() if k not in ('witness','guaranteed_units_by_budget')})
  out[key]=result
 out['meaning']='Pure conditional logic on fixed old votes. Witnesses are hypothetical bit assignments, not votes or a call list.'
 out['denominator']=N
 save('checks/optimistic-effort.json',out)
if __name__=='__main__':main()
