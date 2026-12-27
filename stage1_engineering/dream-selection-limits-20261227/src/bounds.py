"""Exact limits on the training value of choosing between two archived exemplars, with counts fixed."""
import sys,os,json,itertools,hashlib,math,collections
from pathlib import Path
from fractions import Fraction
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(12)
R=Path(__file__).resolve().parents[1]
A=R.parent.parent/'analysis'/R.name
U=R.parent/'dream-roles-20261222'
W=R.parent/'dream-concordance-20261227'
dig=lambda b:hashlib.sha256(b).hexdigest()
sha=lambda p:dig(p.read_bytes())
def get(p,s):
 assert sha(p)==s
 return json.loads(p.read_bytes())
def put(k,d):
 p=R/k;x=(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==x
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(x)
 return dig(x)
def load():
 z=U/'checks/linked.json';y=W/'checks/dual.json'
 assert sha(A/'DECISION.md')=='889f598b912531f762fefdd2ce45bf4d022a1a14434250e773798adf7d28850a'
 assert sha(W/'SHA256SUMS')=='61fc45fdaa43a8f74d28e112a413c24cbb6d290e170665d12bedab491e470071'
 w=get(y,{str(Path(r[66:])):r[:64]for r in (W/'SHA256SUMS').read_text().splitlines()}['checks/dual.json'])
 data=get(z,'d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12')
 assert data.keys()==w.keys()and len(data)==139
 bind=put('checks/origins.json',{str(p.relative_to(R.parent.parent)):sha(p)for p in (A/'DECISION.md',z,y,W/'SHA256SUMS')})
 rows={}
 for i,d in data.items():
  votes=d['votes']
  def win(x,y):return all(k in (1,2)for k in votes[x+'>'+y])
  edge='H'if win('H','B')else'B'if win('B','H')else'?'
  assert edge==w[i]['winners']['BH']
  item={'stratum':edge}
  for a in 'BH':
   accepted=d['d'][a]['vote']=='YY';r=d['d']['R']['vote']
   k=win(a,'R');l=win('R',a)
   assert not(k and l)
   item[a]=dict(qualified=int(accepted),wins_R=int(k),loses_R=int(l),
     supported=int(accepted and r=='NN'and k),opposite=int(d['d'][a]['vote']=='NN'and r=='YY'and l))
  rows[i]=item
 assert collections.Counter(x['stratum']for x in rows.values())=={'B':47,'H':39,'?':53}
 return bind,rows
DIMS={'qualified':1,'wins_R':1,'loses_R':-1,'supported':1,'opposite':-1}
def clip(v):
 # Prefix sums of sorted deltas attain the exact min and max independently.
 return [[sum(sorted(v)[:j]),sum(sorted(v,reverse=True)[:j])]for j in range(len(v)+1)]
def ppass(g,l):
 return g>l and sum(math.comb(g+l,j)for j in range(g,g+l+1))*20<=2**(g+l)
def summary(rows,dim):
 v={k:[]for k in 'HB?'}
 b,h=[sum(r[c][dim]for r in rows.values())for c in 'BH']
 for row in rows.values():v[row['stratum']].append(row['H'][dim]-row['B'][dim])
 cuts={k:clip(val)for k,val in v.items()}
 shell={}
 for k,fix in [('retain',True),('free',False)]:
  unknown=([0,0]if fix else [min(z[0]for z in cuts['?']),max(z[1]for z in cuts['?'])])
  exact=[[]for _ in range(87)];sig=[]
  for g,l in itertools.product(range(40),range(48)):
   lo,hi=(b+cuts['H'][g][j]+cuts['B'][l][j]+unknown[j]for j in range(2))
   right=47+g-l
   exact[right].append((lo,hi))
   if ppass(g,l):sig.append(dict(g=g,l=l,lo=lo,hi=hi))
  curve=[[min(d[0]for d in ar),max(d[1]for d in ar)]for ar in exact]
  def gains(a):
   return min((y-b)*DIMS[dim]for y in a)>0
  robust=next((j for j in range(87)if all(gains(y)for y in curve[j:])),None)
  smallest=min(a['lo']for a in sig);biggest=max(a['hi']for a in sig)
  shell[k]=dict(accuracy=curve,perfect=curve[-1],guarantee_at_least=robust,pass_cells=len(sig),possible_on_pass=[smallest,biggest],
   worst_min=next(a for a in sig if a['lo']==smallest),best_max=next(a for a in sig if a['hi']==biggest),
   matched_gap_witness=max(sig,key=lambda a:(a['hi']-a['lo'],-a['g']-a['l'])))
 widths=[]
 for g,l,q in itertools.product(range(40),range(48),range(54)):
  if not ppass(g,l):continue
  lo,hi=[b+cuts['H'][g][j]+cuts['B'][l][j]+cuts['?'][q][j]for j in range(2)]
  widths.append((hi-lo,-q,-l,-g,lo,hi))
 size,negq,negl,negg,lo,hi=max(widths)
 def certify(extreme):
  chosen=set()
  for st,n in [('H',-negg),('B',-negl),('?',-negq)]:
   ids=[i for i,r in rows.items()if r['stratum']==st]
   order=sorted(ids,key=lambda i:((rows[i]['H'][dim]-rows[i]['B'][dim])*extreme,int(i)))
   chosen.update(order[:n])
  z=sum(r['H'if i in chosen else'B'][dim]for i,r in rows.items())
  assert z==(lo if extreme==1 else hi)
  return sorted(chosen,key=int)
 cert=dict(g=-negg,l=-negl,u=-negq,lo=lo,hi=hi,same_count_gap=size,
    H_for_low=certify(1),H_for_high=certify(-1))
 return dict(B=b,H=h,counts={k:{str(u):v[k].count(u)for u in [-1,0,1]}for k in v},sums=cuts,bounds=shell,certificate=cert)
def run():
 bind,rows=load();info={d:summary(rows,d)for d in DIMS}
 assert [(x['B'],x['H'])for x in info.values()]==[(42,44),(78,75),(26,34),(21,24),(11,13)]
 per=put('checks/cells.json',info)
 main=dict(rows=put('checks/rows.json',rows),entries=40*48*54,summary={d:dict(B=v['B'],H=v['H'],keep=v['bounds']['retain']['perfect'][0],
   free=v['bounds']['free']['perfect'],guaranteed=[v['bounds'][x]['guarantee_at_least']for x in ('retain','free')],
   pass_keep=v['bounds']['retain']['possible_on_pass'],pass_free=v['bounds']['free']['possible_on_pass'],extreme_cell={k:x for k,x in v['certificate'].items()if not k.startswith('H_')})for d,v in info.items()},
   bind=bind,tables=per,positive_direction=DIMS,code=sha(Path(__file__)),questions=139,gpu=0,training=0,labels_requested=0)
 print(put('summary.json',main))
 for k,v in main['summary'].items():print(k,v)
if __name__=='__main__':run()
