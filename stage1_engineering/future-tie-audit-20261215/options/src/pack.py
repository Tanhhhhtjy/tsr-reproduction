from pathlib import Path
import sys,datetime,hmac,hashlib,collections,secrets
O=Path(__file__).resolve().parents[1];sys.path.insert(0,str(O.parent/'src'))
from prepare import R,P,M,E,D,S,A,get,pin,sha,put
sys.path.insert(0,str(S));sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from score_validation import remove_invalid_candidates
from lex import lexical
assert pin(R/'summary.json')=='0c7a4f39039aa5987e7388b5518ced7bc1752241f85df255cf2a4e1cc11502e5'
ids={i for i,t in get(R/'rows.json').items() if t['pair']=='NN' and not t['risk']}
given=get(R/'checks/nn-inventory.json')['rows']
assert set(given)==ids and len(ids)==35
deny=set(get(M/'checks/screen.json')['prior_risk_hashes'])
for v in get(M/'standalone/checks/restricted-hashes.json').values():deny.update([v['original'],v['question'],*v['candidate_hashes']])
old=get(M/'private/texts.json')
for k in get(M/'results.json')['risk']:deny.update(map(sha,old[str(k)].values()))
deny.update(get(E/'dream-signed-20261215/checks/restricted.json')['case_ids'])
for k in get(R/'checks/restricted.json').values():deny.update(k.values())
prev=get(R/'checks/rows.json');spec=get(R/'protocol.json');cores=collections.defaultdict(set)
for k in spec['precluded']:deny.update(prev[k][v] for v in ('q','D1','D2','negative'))
tmp={};questions={}
for name in ('chosen','rejected','future'):
 f=D/f'data/iter1/1_{name}_judgement.json'
 assert pin(f)==spec['bindings'][str(f.relative_to(P))]
 inp=get(f)
 for i in ids:
  r=remove_invalid_candidates(inp[int(i)]);meta=prev[i]
  assert sha(r['prompt'])==meta['q']
  questions[i]=r['prompt']
  for slot,score,txt in zip(r['original_candidate_indices'],r['scores'],r['responses']):
   if sha(txt) in [meta['D1'],meta['D2'],meta['negative']]:cores[i].add(txt.strip())
   if name=='rejected' or score!=5 or not txt.strip() or len(txt)>2500:continue
   cid=sha(i+'\0'+txt.strip());v=tmp.setdefault((i,cid),dict(txt=txt,slots=collections.defaultdict(list)))
   v['slots'][name].append(slot)
assert all(len(cores[i])==3 for i in ids)
answers={k:v for k,v in tmp.items() if v['txt'].strip() not in cores[k[0]]}
assert len(answers)==329
safety={};excl=set()
for (i,c),r in answers.items():
 u=lexical(questions[i],r['txt']);safety[c]=u
 if u['denied'] or {sha(questions[i]),sha(r['txt'])}&deny:excl.add(i)
for i in ids:assert sum(j==i for j,k in answers)==given[i]['distinct_fives']
put(O/'checks/screen.json',dict(before=len(answers),excluded=sorted(excl),checks=safety))
assert not excl, 'adjust planned count to screened rows only before sending'
put(O/'checks/slots.json',{c:dict(idx=i,sha256=sha(v['txt']),slots=v['slots']) for (i,c),v in answers.items()})
key=O/'private/key'
if not key.exists():
 with key.open('xb') as fh:fh.write(secrets.token_bytes(32))
salt=key.read_bytes()
def mix(t):return hmac.new(salt,t.encode(),hashlib.sha256).hexdigest()
teams=['iris lilac sage fern reed hazel'.split(),'moss cove jade sand clay slate'.split()]
panels={seat:{} for team in teams for seat in team}
for j,team in enumerate(teams):
 sequence=[(i,c) for i in sorted(ids,key=lambda i:mix('q'+str(j)+i)) for c in sorted((v for k,v in answers if i==k),key=lambda x:mix('a'+str(j)+x))]
 for index,(i,c) in enumerate(sequence):
  seat=team[index%len(team)]
  panels[seat][mix(seat+c)[:24]]=[i,c]
packets={}
for k,m in panels.items():
 p=O/'review'/k;p.mkdir(exist_ok=True)
 packet=[dict(id=u,prompt=questions[i],answer=answers[i,c]['txt']) for u,(i,c) in sorted(m.items(),key=lambda kv:mix('sort'+kv[0]))]
 assert len(packet) in [54,55] and max(collections.Counter(x['prompt'] for x in packet).values())<=2
 put(p/'packet.json',packet);packets[k]=dict(n=len(packet),sha256=pin(p/'packet.json'));put(p/'binding.json',packets[k])
assert all(sum(list(k) in v.values() for v in panels.values())==2 for k in answers)
put(O/'private/map.json',panels)
put(O/'protocol.json',dict(status='FROZEN',teams=teams,packets=packets,decision=pin(A/'OPTIONS.md'),method='Ancillary developer diagnosis, no new questions or generation. Same-family isolated AI votes. X removes whole question in this audit only, YY on an identical alternative required.',bindings={k:pin(R/k) for k in ['protocol.json','summary.json','rows.json','checks/rows.json','checks/restricted.json','checks/nn-inventory.json','options/src/pack.py','options/src/reader.py','options/review/HOW.md','options/review/RUBRIC.md','options/private/map.json','options/checks/slots.json','options/checks/screen.json']}))
if not (O/'freeze.json').exists():put(O/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=pin(O/'protocol.json')))
print(get(O/'freeze.json'),{n:q['n'] for n,q in packets.items()})
