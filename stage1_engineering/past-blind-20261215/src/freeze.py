import sys,hmac,secrets,datetime,hashlib,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from screen import *
os.umask(0o077)
sc=load(R/'checks/screen.json')
assert not sc['denied'] and sc['sha']==pin(R/'src/screen.py')
qs=build()
key=R/'private/key'
if not key.exists():
 with key.open('xb') as f:f.write(secrets.token_bytes(32))
secret=key.read_bytes()
def digest(t):return hmac.new(secret,t.encode(),hashlib.sha256).hexdigest()
pairs={s:{} for s in ['sun','rain','cloud','mist']}
order=sorted(qs,key=lambda i:digest('panel:'+i))
for j,ix in enumerate(order):
 row=qs[ix]
 seats=['sun','rain','cloud','mist']
 for m,k in enumerate(['P0','P1']):
  flip=int(digest('side:'+ix+':'+k),16)%2
  for seq in range(2):
   seat=seats[seq*2+(j+m)%2]
   cid=digest('id:'+seat+':'+ix)[:24]
   side='left' if seq==flip else 'right'
   pairs[seat][cid]=dict(i=ix,opp=k,chosen=side,stream=seq)
assert all(len(q)==50 for q in pairs.values())
put(R/'private/map.json',pairs)
meta={}
for seat,m in pairs.items():
 folder=R/'review'/seat;folder.mkdir(exist_ok=True)
 packet=[]
 for cid in sorted(m,key=lambda i:digest('ordering:'+i)):
  y=m[cid];q=qs[y['i']];x=q['chosen'];z=q[y['opp']]
  if y['chosen']=='right':x,z=z,x
  packet.append(dict(id=cid,question=q['question'],left=x,right=z))
 assert len(set(r['question'] for r in packet))==len(packet)==50
 assert len({v['i'] for v in m.values() if v['opp']=='P0'})==25
 put(folder/'packet.json',packet)
 meta[seat]=dict(sha256=pin(folder/'packet.json'),n=len(packet))
 put(folder/'binding.json',meta[seat])
for i in qs:
 for k in ('P0','P1'):
  entries=[x for m in pairs.values() for x in m.values() if x['i']==i and x['opp']==k]
  assert len(entries)==2 and {v['chosen'] for v in entries}=={'left','right'} and {v['stream'] for v in entries}=={0,1}
st=R/'protocol.json'
put(st,dict(state='FROZEN',scope='Existing development answers only. Four isolated fresh reviewers. No tuning or new generation.',map=pin(R/'private/map.json'),packets=meta,independence='same-family fresh isolated sessions, no reviewer sees the other comparator for a question',panels='50 unique questions. Each reviewer gets 25 of each source. Both answers are swapped across reviews of each pair. No retries, refills or tiebreak votes.',source=pin(old/'row-hashes.json'),science=pin(P/'analysis/past-blind-20261215/DECISION.md'),bindings={f:pin(R/f) for f in ['src/screen.py','src/freeze.py','src/reader.py','checks/screen.json','review/RUBRIC.md']},categories='Translate left/right to original chosen (+) vs alternative (-). Both reviewers same winner -> signed consensus. Strong only if both say 2. Double tie and mixed tie are separate. Opposite preferences split. U abstention. X excludes whole question. Keep full original denominators.',near='Both rate 1 or T. Split into small consensus on either side, double ties, and others. Never infer ties from split votes. Diagnostic, no promotion.',target='P0 W>0.8 and abs(P1 W)<0.1, including order-conflict 12. Controls old easy and now W<=-0.1 and old easy now easy, plus full paired sample.',cost='no GPUs or external APIs'))
f=R/'freeze.json'
if not f.exists():put(f,dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),protocol=pin(st)))
assert load(f)['protocol']==pin(st)
print(load(f))

