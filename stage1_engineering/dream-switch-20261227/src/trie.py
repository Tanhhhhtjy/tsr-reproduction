"""Each physical location is one unique prefix within the block. No cross-branch attention."""
import numpy as np
def build(chosen,jobs):
 table={};it=[];pos=[];trace={};depth=[]
 for name in chosen:
  v=jobs[name]
  prev=-1;chain=[]
  for h,token in enumerate(v):
   row=(prev,token)
   if row not in table:
    table[row]=len(it)
    it.append(token);pos.append(h);depth.append(prev)
   prev=table[row];chain.append(prev)
  trace[name]=chain
 n=len(it);row=np.zeros((n,n),dtype=np.bool_)
 for i,p in enumerate(depth):
  if p!=-1:
   assert p<i
   row[i,:i]=row[p,:i]
  row[i,i]=True
 for k,ch in trace.items():
  assert jobs[k]==[it[q]for q in ch]
  assert ch==np.flatnonzero(row[ch[-1]]).tolist()
 where=[trace[k][-1]for k in chosen]
 assert len(set(where))==len(chosen) and (row.sum(axis=1)==np.array(pos)+1).all()
 return it,pos,row,where
