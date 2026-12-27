import hmac,sys,os,secrets,datetime,hashlib
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,P,get,pin,store,sha
C=R/'census';d=get(C/'rows.json');f=get(C/'checks/orientation.json')['cap']['flags'];old=get(R/'private/texts.json')
assert get(C/'checks/recomputed.json')['verified']['cap']['opportunity']==35
byhash={}
for fld in [R,C]:
 for ff in (fld/'review').glob('*/packet.json'):
  for t in get(ff):
   for side in ['left','right']:byhash[sha(t[side])]=t[side]
rec={}
hashes=get(C/'checks/inventory.json')
for k,ab in f.items():
 if not any(ab):continue
 assert not d[k]['risk']
 w=old[k]['g'];assert sha(w)==hashes[k]['chosen'] and len(w)<=2500
 rec[k,'g']=dict(prompt=old[k]['q'],answer=w)
 if ab==[0,1]:
  choices=[(abs(v['delta']),v['first'],x) for x,v in d[k]['items'].items() if v['label']=='other_slight' and v['length']<=2500]
  cid=min(choices)[2];t=byhash[hashes[k]['candidates'][cid]['text_hash']]
  assert sha(k+'::'+t.strip())==cid and abs(len(w)-len(t))<=100
  rec[k,'v']=dict(prompt=old[k]['q'],answer=t)
assert len(rec)==81
key=S/'private/key'
if not key.exists():
 with key.open('xb') as t:t.write(secrets.token_bytes(32))
secret=key.read_bytes()
def rnd(x):return hmac.new(secret,x.encode(),hashlib.sha256).hexdigest()
names='one two three four'.split()
m={x:{} for x in names}
for num in [0,1]:
 for subset in [True,False]:
  ids=sorted([i for i,t in rec if t=='g' and ((i,'v') in rec)==subset],key=lambda i:rnd(str(num)+'order'+i))
  for idx,i in enumerate(ids):
   for t in ('gv' if subset else 'g'):
    name=names[num*2+(idx+int(t=='v'))%2]
    m[name][rnd(name+i+t)[:24]]=[i,t]
pack={}
for nm,x in m.items():
 folder=S/'review'/nm;folder.mkdir(exist_ok=True)
 raw=[dict(id=b,**rec[tuple(x[b])]) for b in sorted(x,key=lambda t:rnd('sort'+t))]
 assert len(set(t['prompt'] for t in raw))==len(raw) and len(raw) in [40,41]
 store(folder/'packet.json',raw)
 pack[nm]=dict(n=len(raw),sha256=pin(folder/'packet.json'));store(folder/'binding.json',pack[nm])
for k in rec:assert sum(list(k) in v.values() for v in m.values())==2
store(S/'private/map.json',m)
spec=get(P/'engineering/dream-signed-20261215/protocol.json')
assert pin(S/'review/RUBRIC.md')==pin(R.parent/'dream-signed-20261215/review/RUBRIC.md')
store(S/'protocol.json',dict(state='FROZEN',direction='exploratory after seeing votes. No reclassification. Both Y required. X drops entire question. No new data or training.',decision=pin(P/'analysis/past-matched-20261215/STANDALONE.md'),packets=pack,method='4 fresh isolated same-family AI reviewers, 2 per text. Unique question per seat. No outside sources.',files={k:pin(R/k) for k in ['census/rows.json','census/checks/orientation.json','census/checks/inventory.json','standalone/src/prepare.py','standalone/src/reader.py','standalone/review/RUBRIC.md','standalone/private/map.json']}))
if not (S/'freeze.json').exists():store(S/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=pin(S/'protocol.json')))
print(get(S/'freeze.json'),{n:v['n'] for n,v in pack.items()})

