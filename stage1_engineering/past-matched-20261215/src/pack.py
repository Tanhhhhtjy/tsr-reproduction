from pathlib import Path
import os,sys,hmac,hashlib,secrets,datetime,collections
sys.path.insert(0,str(Path(__file__).parent));from select_pool import *
D=R/'private';K=D/'key'
if not K.exists():
 with K.open('xb') as f:f.write(secrets.token_bytes(32))
key=K.read_bytes()
def blind(txt):return hmac.new(key,txt.encode(),hashlib.sha256).hexdigest()
data=get(D/'texts.json')
meta=get(R/'checks/ours.json')
assert len(data)==147 and not get(R/'checks/screen.json')['denied']
names=['elm','oak','fir','ash','cedar','maple','teak','birch']
mapped={x:{} for x in names};originals={};pkts={}
for series in range(2):
 for group in ['ab','a','b']:
  pool=sorted([i for i in data if meta[i]['set']==group],key=lambda i:blind(str(series)+'set'+i))
  for pos,i in enumerate(pool):
   for k in group:
    track=(pos+int(k=='b')+int(group=='b'))%4
    name=names[4*series+track]
    side=(int(blind(i+'/'+k),16)%2)^series
    cid=blind(name+'ticket'+i+k)[:24]
    mapped[name][cid]=dict(index=i,source=k,chosen='right' if side else 'left',series=series)
    t=data[i];x,y=t['g'],t[k]
    if side:x,y=y,x
    originals[cid]=dict(id=cid,question=t['q'],left=x,right=y)
assert len(originals)==414
for seat,p in mapped.items():
 packet=[originals[x] for x in sorted(p,key=lambda n:blind('shuffle'+n))]
 assert len(set(r['question'] for r in packet))==len(p)
 assert len(p) in (51,52,53)
 d=R/'review'/seat;d.mkdir(exist_ok=True)
 store(d/'packet.json',packet)
 pkts[seat]=dict(n=len(p),sha256=pin(d/'packet.json'));store(d/'binding.json',pkts[seat])
 print(seat,len(p),sum(len(v) for x in packet for k,v in x.items() if k!='id'))
store(D/'mapping.json',mapped)
for i in data:
 for k in meta[i]['set']:
  gg=[x for seat,v in mapped.items() for bid,x in v.items() if x['index']==i and x['source']==k]
  assert len(gg)==2 and {x['series'] for x in gg}=={0,1} and {x['chosen'] for x in gg}=={'left','right'}
spec=dict(state='FROZEN',review_independence='Eight fresh, isolated, same-family AI review sessions, two per pair, reversed order. Each session receives at most one pair from a question. No adjudication or refills.',packets=pkts,primary='Old ours S300 minus S100, 200 rows. Unchanged D2 chosen, within each of two 7-slot pools exclude blanks and stripped identities, nearest Unicode length, ties first. Do not condition on old grades. At most 100 chars absolute. One order per independent review. X anywhere excludes full question from qualitative contrasts but retained as lost opportunity in 200.',deployment='Length-nearest across both sources, older first on tie. Distinct answers. No blind vote for deployment. Report separately the potential best of these two candidates using the votes as a descriptive ceiling only. Not ceiling of 14 nor of other rules.',endpoints='Primary positive both reviewers call the archived chosen slightly better. Also agreement at either magnitude, clear advantage, reversal, abstention and ties separately, without treating disagreement as a tie. Retain nominal denominators and safe counts. Paired analysis on supported questions with both sources, counts and exact paired two-sided binomial test for primary on discordant questions. No promotion rule, no coefficient tuning.',cap='Original flow no cap change. Also show <=2500 for both texts as sensitivity. Never truncate or choose another answer after votes.',science=pin(P/'analysis/past-matched-20261215/DECISION.md'),bindings={f:pin(R/f) for f in ['src/select_pool.py','src/reader.py','src/pack.py','checks/ours.json','checks/collab.json','checks/screen.json','coverage.json','private/mapping.json','private/texts.json','review/RUBRIC.md']},resource='Existing archive, no new questions, no candidate generation or model scoring, no GPU, training or external API.')
store(R/'protocol.json',spec)
if not (R/'freeze.json').exists():store(R/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),protocol=pin(R/'protocol.json'),pre_release=True))
print(get(R/'freeze.json'))

