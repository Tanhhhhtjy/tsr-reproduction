"""Define a prefix tree with no access to answers or task ids. Flattening the mask must recover the original."""
import os
def split(rows):
 assert rows and len(rows)%4==0
 # Four adjacent leaves for one request, ordered by length and hashed id.
 leaves=[r['pre'] for r in rows]
 branch=[os.path.commonprefix(leaves[i:i+4])for i in range(0,len(leaves),4)]
 root=os.path.commonprefix(branch)
 assert len(root)>0
 b=[q[len(root):]for q in branch]
 l=[q[len(branch[i//4]):]for i,q in enumerate(leaves)]
 assert min(map(len,b))>0 and min(map(len,l))>0
 assert all(root+b[i//4]+l[i]==seq for i,seq in enumerate(leaves))
 tails=[t for r in rows for t in r['tail']]
 assert len(set(map(len,tails)))==1
 return [root],b,l,tails
def steps(g):
 return (sum(len(s)for h in g for s in h),sum(max(map(len,h))*len(h)for h in g))
def batches(gr,rows,size):
 byq=[]
 for ids in gr:
  order=sorted(ids,key=lambda k:rows[k]['pre'])
  assert len(order)==8
  byq.extend([order[:4],order[4:]])
 def key(leaf):
  r=[rows[u]['pre']for u in leaf]
  return max(map(len,r)),len(os.path.commonprefix(r)),leaf[0]
 byq.sort(key=key)
 assert len(byq)==128 and size>=2 and not(len(byq)%size)
 for pos in range(0,len(byq),size):
  yield [uid for row in byq[pos:pos+size] for uid in row]
