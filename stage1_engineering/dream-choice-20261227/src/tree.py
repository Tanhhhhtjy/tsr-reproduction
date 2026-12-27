"""Bound left padding and batch by physical length with no source, outcome or role input."""
import os
def split(rows):
 assert rows
 pre=[r['pre']for r in rows]
 common=os.path.commonprefix(pre)
 root=common[:min(len(common),min(map(len,pre))-1)]
 leaf=[p[len(root):] for p in pre]
 assert root and min(map(len,leaf))>0
 tail=[t for r in rows for t in r['tail']]
 assert len(set(map(len,tail)))==1
 return [root],leaf,tail
def steps(g):
 return (sum(len(s)for h in g for s in h),sum(max(map(len,h))*len(h)for h in g))
def batches(rows):
 # Predetermined sorting and partition to trade padded work for one more batch.
 order=sorted(rows,key=lambda k:(len(rows[k]['pre']),k))
 best=[(0,[])]
 for i,u in enumerate(order,1):
  options=[]
  for j in range(i-1,max(-1,i-25),-1):
   ids=order[j:i]
   if (len(rows[u]['pre'])+2*len(rows[u]['tail'][0]))*(i-j)>5120:break
   num,pad=steps(split([rows[k]for k in ids]))
   c,cls=best[j];options.append((c+pad+220,cls+[ids]))
  best.append(min(options))
 units=best[-1][1]
 assert [v for pack in units for v in pack]==order
 return units
