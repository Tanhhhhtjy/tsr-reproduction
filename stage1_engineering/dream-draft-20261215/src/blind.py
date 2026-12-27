"""Compare all answers in isolation, including over-cap for a separate descriptive decomposition."""
from pathlib import Path
import sys,hmac,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from intake import *
cfg=protocol()
raw=read(receipt('base'));seal=read(R/'checks/gen-seal.json')
assert raw['n']==177 and raw['protocol']==hfile(R/'protocol.json') and seal['base']==hfile(receipt('base'))
jobs=read(R/'inputs/jobs.json');ls=read(R/'checks/binding.json')['layouts']
qs=read(R/'private/frame.json');deny=set(read(R/'private/veto-hashes.json'))
bodies={};byid=collections.defaultdict(set);mat=[];screen={}
for j,x in zip(jobs,raw['rows'],strict=True):
 i=j['id'];arm=j['slot'];t=x['text'];q=qs[i]['q'];check=ls[i+'-'+arm]
 assert (i,arm,j['seed'])==(x['id'],x['slot'],x['seed']) and x['formatted_hash']==check['prompt']
 assert digest(json.dumps(x['prompt_ids']))==check['ids'] and digest(t)==x['output_hash'] and len(x['token_ids'])<=1024
 assert x['finish']=='stop' or (x['finish']=='length' and len(x['token_ids'])==1024)
 uid=digest(i+'\0'+t.strip());s=lexical(q,t);screen[uid]=s
 assert not s['denied'] and not digest(t) in deny and not uid in deny
 if t.strip():bodies.setdefault(uid,dict(prompt=q,answer=t));byid[i].add(uid)
 mat.append(dict(i=i,arm=arm,uid=uid,finish=x['finish'],chars=len(t),legal=bool(t.strip() and len(t)<=2500 and x['finish']=='stop')))
write(R/'checks/output-screen.json',screen)
write(R/'private/items.json',mat)
keyfile=R/'private/blinding.key'
if not keyfile.exists():
 with keyfile.open('xb') as f:f.write(os.urandom(32))
key=keyfile.read_bytes()
def h(*parts):return hmac.new(key,'|'.join(parts).encode(),hashlib.sha256).hexdigest()
seats={};meta={}
for a,panel in enumerate(cfg['review']['panels']):
 group={n:{} for n in panel}
 for i,refs in byid.items():
  names=sorted(panel,key=lambda n:h('assign',n,i))
  for n,ref in zip(names,sorted(refs)):
   group[n][h('id',n,ref)[:24]]=ref
 for n in panel:
  p=R/'review'/n/'packet.json'
  seats[n]={k:group[n][k] for k in sorted(group[n],key=lambda key:h('display',n,key))}
  rows=[dict(id=k,**bodies[ref]) for k,ref in seats[n].items()]
  assert len(set(z['prompt'] for z in rows))==len(rows)
  write(p,rows)
  meta[n]=dict(sha256=hfile(p),n=len(rows))
  write(p.parent/'binding.json',meta[n])
 assert sorted(v for n in panel for v in seats[n].values())==sorted(bodies)
write(R/'private/maps.json',seats)
audit=dict(n=len(bodies),bindings=meta,blind_votes=sum(s['n'] for s in meta.values()),map_sha=hfile(R/'private/maps.json'),source=hfile(receipt('base')),code=hfile(Path(__file__)),sealed_utc=utc(),flags=sum(any(v.values()) for v in screen.values()))
if (R/'checks/pack.json').exists():audit['sealed_utc']=read(R/'checks/pack.json')['sealed_utc']
write(R/'checks/pack.json',audit)
progress('INDEPENDENT_REVIEW',unique=len(bodies),votes=audit['blind_votes'],gpu_seconds=read(R/'resource-ledger.json')['seconds'])
print('unique',len(bodies),'packets',{n:len(t) for n,t in seats.items()},'flags',audit['flags'])
