"""Create two separate blind review panels using private shuffled keys; audit has no access to answers."""
import sys,os,hmac,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from lex import lexical
os.umask(0o077)
cfg=protocol()
kind='review'
st='notes' if kind=='audit' else 'answers'
raw=read(receipt(st));assert hfile(receipt(st))==read(R/'checks'/(st+'-seal.json'))[st]
assert raw['protocol']==hfile(R/'protocol.json') and raw['source']==hfile(R/'src/worker.py')
f=read(R.parent/'inputs/frame.json');deny=set(read(R.parent/'private/deny.json'));jobs=read(R/'inputs'/(st+'.json'))
covered=set(read(R.parent/'private/review-maps.json')['refs'].values())
shared={}
rows={};by_i=collections.defaultdict(set);lookup={};safety={};ids={}
for j,x in zip(jobs,raw['rows'],strict=True):
 i=x['id'];a=x['slot'];y=x['text'];q=f[i]['q']
 assert (i,a,x['seed'])==(j['id'],j['slot'],j['seed']) and digest(y)==x['output_hash']
 assert x['finish'] in ['stop','length'] and 0<len(x['token_ids'])<=cfg[st]['max_tokens']
 ref=digest(i+'\0'+y.strip())
 s=lexical(q,y);safety[ref]=s
 assert not s['denied'] and digest(y) not in deny and ref not in deny
 if ref in covered:
  shared[i+a]=ref;continue
 by_i[i].add(ref);ids[i+a]=ref
 p=q if kind=='review' else 'REQUEST:\n'+q+'\n\nEXAMPLE CANDIDATE:\n'+f[i]['draft']
 t=y if kind=='review' else 'PROPOSED TEST:\n'+y
 rows.setdefault(ref,dict(prompt=p,answer=t))
assert len(ids)+len(shared)==len(jobs)
write(R/'checks/shared.json',shared)
kp=R/'private'/(kind+'.key')
if not kp.exists():
 with kp.open('xb') as w:w.write(os.urandom(32))
secret=kp.read_bytes()
def key(*ss):return hmac.new(secret,'|'.join(ss).encode(),hashlib.sha256).hexdigest()
packets={};maps={};meta={}
for a,b in cfg['review'][kind]:
 maps[a]={};maps[b]={}
 for i in by_i:
  targets=sorted([a,b],key=lambda n:key('assign',n,i))
  for n,u in zip(targets,sorted(by_i[i])):
   maps[n][key('code',n,u)[:24]]=u
 for n in [a,b]:
  pieces=[dict(id=k,**rows[maps[n][k]]) for k in sorted(maps[n],key=lambda k:key('display',n,k))]
  assert len(set(z['prompt'] for z in pieces))==len(pieces)
  dr=R/kind/n
  write(dr/'packet.json',pieces)
  meta[n]=dict(sha256=hfile(dr/'packet.json'),n=len(pieces))
  write(dr/'binding.json',meta[n])
 assert sorted(list(maps[a].values())+list(maps[b].values()))==sorted(rows)
mapping=R/'private'/(kind+'-maps.json')
write(mapping,dict(refs=ids,maps=maps))
write(R/'checks'/(kind+'-screen.json'),safety)
record=dict(bindings=meta,unique=len(rows),reviews_expected=2*len(rows),tasks=raw['n'],receipts=hfile(receipt(st)),maps=hfile(mapping),screen=hfile(R/'checks'/(kind+'-screen.json')),script=hfile(Path(__file__)),utc=utc())
write(R/'checks'/(kind+'-pack.json'),record)
progress('REVIEW_'+kind.upper(),gpu_seconds=read(R/'resource-ledger.json')['seconds'],pending=record['reviews_expected'],estimated_gpu_remaining=85 if kind=='audit' else 0)
print('packed',kind,raw['n'],{k:v['n'] for k,v in meta.items()},len(rows),'distinct')
