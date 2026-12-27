"""Count coverage of previous and supplemental endpoints without changing any votes."""
from pathlib import Path
import json,hashlib,collections
r=Path(__file__).resolve().parents[1];e=r.parent
q=e/'judge-pairwise-probe-20261209/formal'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proto=read(r/'protocol.json')
assert sha(q/'blind-join.json')==proto['prior_ballots']
prev=read(q/'blind-join.json')
assert sha(q/'pairs-T3.json')==read(q/'evidence-index.json')['artifact_sha256']['pairs-T3.json']
idx=read(q/'pairs-T3.json')
a=e/'judge-paircal-hh-20261214/postmortem/verification.json'
assert sha(a)==proto['audit']
groups=read(a)['selection_checks']
assert sha(r/'summary.json')==read(r/'verification.json')['summary']
assert sha(r/'decisions.json')==read(r/'summary.json')['details']
dec={t['pair_hash']:t for t in read(r/'decisions.json')}
selected=set();merged={}
for arm in ['old','cal']:
 by=collections.defaultdict(collections.Counter)
 for g in groups:
  if not g[arm]:continue
  z=g[arm];k=z['edge'];selected.add(k)
  assert (k in prev) ^ (k in dec)
  if k in prev:
   votes=prev[k]['votes']
   assert votes[0]==votes[1]!=0 and idx[k]['slots'][int(votes[0]<0)]==z['chosen']
   by['previous']['support']+=1
  else:by['supplement'][dec[k]['consensus']]+=1
 by['all']=by['previous']+by['supplement']
 merged[arm]=dict(by)
assert len(selected)==11 and set(dec)==selected-set(prev)
sides=[]
for x in dec.values():
 if x['group'] not in proto['main']:continue
 assert x['consensus'] in ('support','unresolved','reverse')
 if x['consensus']!='support':continue
 pos=[]
 for side in 'ab':
  votes={z['blind_id']:z['choice'] for z in map(json.loads,(r/side/'votes.jsonl').read_bytes().splitlines())}
  pos.append(votes[x[side]['id']])
 sides.append(''.join(pos))
print(json.dumps(dict(arm_counts=merged,union=len(selected),previous=len(selected&set(prev)),supplemental=len(dec),support_display_side=collections.Counter(sides),note='Different blind sessions, partly overlapping selected sets, no estimate of relative training benefit.'),sort_keys=True,indent=2))
