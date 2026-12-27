from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from openings import *
def common(x,y):
 return next((k for k,(j,l)in enumerate(zip(x,y)) if j!=l),min(len(x),len(y)))
def collision(rows,k):
 byp=defaultdict(lambda:Counter());bya=defaultdict(lambda:Counter())
 different=0;same=0;within=0;off=0
 for x in rows:
  key,q,i,a,cl=x
  byp[q[:k]][cl]+=1;bya[q[:k],a][cl]+=1
  if cl!='YY':continue
  for _,t,j,b,label in rows:
   if label!='NN' or q[:k]!=t[:k]:continue
   if a==b:within+=1
   elif i==j:same+=1
   else:off+=1
   different+=1
 def floor(t):return sum(min(v['NN'],v['YY']) for v in t.values())
 assert different==sum(v['NN']*v['YY'] for v in byp.values())
 return dict(pairs=different,has=int(bool(different)),same=same,same_n=int(bool(same)),within=within,within_n=int(bool(within)),
     off=off,off_n=int(bool(off)),excluding_match=int(bool(off+within)),bound=floor(byp),bound_arm=floor(bya))
def main():
 record(G/'JOIN.md','a7007eaacb429a41da82ff212d5ea580f7d6ea1c81a660cffe032f249ca142be')
 t=record(R/'checks/supply.json','fb6bac1f71ac5f7ef404717ca5d7e9ea0a793e2ae4fc5829bffbdb0c726f6a79')
 sup=dct(t)['roots']
 raw,kind,sd,meta=collect()
 vote=past('fresh','run/votes');roots={};tags=Counter()
 for s in sorted(raw):
  rows=[]
  for a in arms:
   for i,y in enumerate(raw[s][a]):
    key,why=sd[s,a,i]
    if why is not None:continue
    label=''.join(vote.get(key,['unread']))
    rows.append((key,y,i,a,label));tags[label]+=1
  per={str(k):collision(rows,k) for k in (1,8,32,64,1024)}
  assert per['8']['pairs']==sup[s]['either']['split_pairs']
  paired={}
  for a,b in ('hb','bh'):
   for _,text,i,origin,flag in rows:
    if origin!=a or flag!='YY':continue
    key,why=sd[s,b,i]
    cat=why or ''.join(vote.get(key,['unread']))
    assert a not in paired
    paired[a]=dict(other=cat,k=common(text,raw[s][b][i]),slot=i)
  assert len(paired)==sum(sup[s][a]['coverage'] for a in arms)
  roots[s]=dict(source=sup[s]['state'],pairs=paired,col=per)
 def label(side,keys):
  data=[roots[s]['pairs'][side] for s in keys if side in roots[s]['pairs']]
  compare=Counter(d['other']for d in data)
  nn=sorted(u['k']for u in data if u['other']=='NN')
  return dict(n=len(data),other=compare,nnmax=max(nn,default=None),n_dist=Counter(nn),nn={str(k):sum(v>=k for v in nn) for k in (1,8,32,64)})
 def group(keys):
  return dict(n=len(keys),joint={k:dict(sum((Counter(roots[s]['col'][k])for s in keys),Counter()))for k in ('1','8','32','64','1024')},**{a:label(a,keys)for a in arms})
 sums={d:group([s for s in roots if roots[s]['source']==d])for d in ('00','10','01','11')}
 out=dict(all=group(list(roots)),split=sums,labels=tags,roots=roots,inputs=pins,source=sha(Path(__file__)))
 print(write('checks/overlap.json',out))
if __name__=='__main__':main()
