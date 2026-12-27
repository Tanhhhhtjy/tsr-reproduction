"""Seal two separate random permutations in balanced, single-question-per-reviewer blocks."""
import sys,hmac,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
def assign(group,items,panels,bindings):
 keyfile=R/'private'/(group+'.key')
 if not keyfile.exists():
  with keyfile.open('xb') as f:f.write(os.urandom(32))
 key=keyfile.read_bytes()
 def tag(*parts):return hmac.new(key,'|'.join(parts).encode(),hashlib.sha256).hexdigest()
 assert len(panels)==2
 names=sum(panels,[]);assert len(set(names))==len(names)
 maps={};meta={};tot=0
 for seats in panels:
  bags={n:{} for n in seats}
  for i in sorted(items,key=lambda x:tag('topic',seats[0],x)):
   names=sorted(seats,key=lambda n:(len(bags[n]),tag('seat',n,i)))
   keys=sorted(items[i],key=lambda x:tag('slot',i,x,seats[0]))
   assert len(names)>=len(keys)
   for n,k in zip(names,keys):bags[n][tag('id',n,i,k)[:24]]=[i,k]
  for n,m in bags.items():
   assert len(set(i for i,k in m.values()))==len(m)
   ids=sorted(m,key=lambda v:tag('order',v));maps[n]=m
   arr=[dict(id=x,**items[m[x][0]][m[x][1]]) for x in ids]
   assert len(set(v['prompt'] for v in arr))==len(arr)
   folder=R/'review'/n;folder.mkdir(exist_ok=True)
   p=folder/'packet.json';write(p,arr)
   meta[n]=dict(n=len(arr),sha256=hfile(p));write(folder/'binding.json',meta[n]);tot+=len(arr)
  assert sorted(tuple(y) for t in bags.values() for y in t.values())==sorted((i,k) for i in items for k in items[i])
 assert tot==2*sum(map(len,items.values()))
 mp=R/'private'/(group+'-map.json');write(mp,maps)
 mf=R/'checks'/(group+'-pack.json')
 out=dict(teams=panels,seats=meta,total=tot,map_sha=hfile(mp),bindings=bindings,code=hfile(Path(__file__)),sealed_utc=read(mf)['sealed_utc'] if mf.exists() else utc())
 write(mf,out);print('votes',tot,{n:b['n'] for n,b in meta.items()})
 return out
def collect(group,safety_only=False):
 cfg=read(R/'checks'/(group+'-pack.json'));maps=R/'private'/(group+'-map.json');assert hfile(maps)==cfg['map_sha']
 recorded=dict(line.split() for line in (R/'logs'/(group+'-returns.txt')).read_text().strip().splitlines() if line.strip())
 assert sorted(recorded)==sorted(cfg['seats'])
 m=read(maps);out={};risk=set();n=0;seals={}
 for panel in cfg['teams']:
  for seat in panel:
   folder=R/'review'/seat;p=folder/'packet.json';proof=folder/'receipt.json';votes=folder/'votes.json'
   c=read(proof);assert c['complete'] and c['packet']==hfile(p)==cfg['seats'][seat]['sha256'] and c['votes']==hfile(votes)==recorded[seat]
   v=read(votes);assert len(v)==len(m[seat])==c['n'] and set(v)==set(m[seat])=={z['id'] for z in read(p)}
   for j,(vote,reason) in v.items():
    i,k=m[seat][j]
    if vote=='X':risk.add(i)
    if not safety_only:out.setdefault(i,{}).setdefault(k,[]).append(vote)
    n+=1
   seals[seat]=dict(receipt=hfile(proof),votes=hfile(votes))
 assert n==cfg['total']
 return out,sorted(risk),seals
def prepare():
 d=protocol()
 f=R/'private/initial.json'
 items={i:{k:dict(prompt=v['q'],answer=a) for k,a in v.items() if k!='q'} for i,v in read(f).items()}
 cfg=assign('candidate',items,d['panels']['candidate'],dict(frame=hfile(f),freeze=hfile(R/'freeze.json')))
 progress('PRE_INFERENCE_BLIND_REVIEW',expected=cfg['total'],gpu_seconds=0)
def permit():
 d=protocol()
 _,bad,seals=collect('candidate',True)
 z=read(R/'private/initial.json')
 ok={i:v for i,v in z.items() if i not in bad}
 info={i:read(R/'checks/intake.json')[i]['panel'] for i in ok}
 body=dict(passed=True,receipts=seals,withheld=bad,n=len(ok),panels=collections.Counter(info.values()),allow=sorted(ok,key=int))
 write(R/'checks/safe.json',body)
 print('admitted',body['panels'],'withdrawn',len(bad))
if __name__=='__main__':
 {'prepare':prepare,'permit':permit}[sys.argv[1]]()

