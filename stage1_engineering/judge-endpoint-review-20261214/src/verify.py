"""Independent join via verbatim content hashes instead of blind order mapping."""
from pathlib import Path
from hashlib import sha256
import collections,json,os
os.umask(0o077)
D=Path(__file__).resolve().parents[1];E=D.parent
Q=E/'judge-pairwise-probe-20261209'
A=E/'judge-paircal-hh-20261214/postmortem/verification.json'
sha=lambda p:sha256(p.read_bytes()).hexdigest()
text=lambda t:sha256(t.encode()).hexdigest()
get=lambda p:json.loads(p.read_bytes())
rows=lambda p:[json.loads(t) for t in p.read_bytes().splitlines()]
proto=get(D/'protocol.json');data=get(D/'summary.json')
assert sha(A)==proto['audit'] and sha(Q/'pair-index.jsonl')==proto['source_index']
assert data['protocol']==sha(D/'protocol.json') and data['details']==sha(D/'decisions.json')
assert data['source']==sha(D/'src/join.py') and data['session_seal']==sha(D/'votes-sealed.json')
pool={i['pair_id']:i for i in rows(Q/'pair-index.jsonl') if i['panel']=='pool'}
index={}
for g in get(A)['selection_checks']:
 for k in ('old','cal'):
  v=g[k]
  if not v or v['reviewed']:continue
  z=pool[v['edge']]
  signature=(z['question_sha256'],*sorted(z['candidate_sha256']))
  group='shared' if g['category']=='same' else g['category'] if k=='cal' else 'old_only'
  desc=(v['edge'],group,z['candidate_sha256'][z['slots'].index(v['chosen'])])
  assert signature not in index or index[signature]==desc
  index[signature]=desc
assert len(index)==9
assert not {v[0] for v in index.values()}&set(get(Q/'formal/blind-join.json'))
rank={};idsets=[]
for arm in 'ab':
 f=D/arm
 assert sha(f/'questions.jsonl')==proto['blind'][arm]['packet'] and sha(f/'votes.jsonl')==get(D/'votes-sealed.json')['pins'][arm]['votes']
 votes={v['blind_id']:v for v in rows(f/'votes.jsonl')}
 assert len(votes)==9
 idsets.append(set(votes));rank[arm]={}
 for row in rows(f/'questions.jsonl'):
  a,b=text(row['response_a']),text(row['response_b'])
  k,group,chosen=index[(text(row['question']),*sorted([a,b]))]
  vote=votes[row['blind_id']]
  chosen_text={'A':a,'B':b,'TIE':None}[vote['choice']]
  rank[arm][k]=(group,'tie' if chosen_text is None else 'support' if chosen_text==chosen else 'reverse',vote['reason'])
assert len(rank['a'])==len(rank['b'])==9 and not idsets[0]&idsets[1]
counts=collections.defaultdict(collections.Counter)
for x in get(D/'decisions.json'):
 g=x['group'];k=x['pair_hash'];v=[]
 for who in 'ab':
  panel,decision,reason=rank[who][k]
  assert (panel,decision,reason)==(g,x[who]['verdict'],x[who]['reason'])
  v.append(decision)
 c=v[0] if v[0]==v[1] and v[0]!='tie' else 'unresolved'
 assert c==x['consensus']
 for z in (g,'primary' if g in ('added','changed') else 'other','all'):counts[z][c]+=1
for z in data['counts']:
 assert sum(counts[z].values())==data['counts'][z]['n']
 for c in ['support','reverse','unresolved']:assert counts[z][c]==data['counts'][z][c]
print(json.dumps(dict(passed=True,reconstructed_sides=18,uses_blinding_map=False,previous_votes_repeated=0,unique_pairs=9,summary=sha(D/'summary.json'),program=sha(Path(__file__))),indent=2))
