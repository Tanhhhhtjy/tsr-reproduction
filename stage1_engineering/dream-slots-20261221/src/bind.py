"""Reconstruct the retained same-seed requests. Only lengths, hashed keys, grades and indices leave this process."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert f(A/'DECISION.md')=='8ecee06908c4244ddc39b7f0dfd3fd895078cf03082417cfa85428bb970001cc'
p=load(F,'protocol.json')
original=load(F,'checks/independent-all.json')
assert original['complete'] and original['protocol']==f(F/'protocol.json')=='8ff882f78eb1eaf768d8f968b2b41eb896e6b8afe02dce22370adf90db6cd5e3'
for k in ('src/worker.py','src/eligibility.py','src/candidates.py','src/proof.py'):load(F,k)
risk=load(F,'checks/ballots.json');votes=load(F,'run/votes.json')
assert risk['vote_map']==f(F/'run/votes.json')
questions=load(F,'run/questions-measured.json')
prev=load(L,'checks/new-rows.json')
coverage={v['root']:v for v in load(T,'checks/reserve-rows.json')}
common={v['root']:v for v in load(V,'checks/mix-rows.json')}
qset={v['root'] for v in questions}
assert set(coverage)==set(common)==qset and len(qset)==len(questions)==len(prev)==459
q=load(F,'inputs/questions.json')
assert qset.isdisjoint(risk['all_risk']) and {s['id'] for s in q}==qset|set(risk['all_risk'])
seeds={r['id']:r['seeds'] for r in q if r['id'] in qset};del q
assert len({x for z in seeds.values() for x in z})==3213
genseal=load(F,'checks/gen-seal.json')
slots={(v['root'],v['arm'],v['slot']):v for v in load(F,'run/slots.json') if v['root'] in qset}
assert len(slots)==6426
scores={v['key']:v['score'] for v in load(F,'run/scores.json') if v['root'] in qset}
ord0=load(F,'run/order.json')
seen=set();ledger={};models={}
for shard in sorted(genseal):
 arm=shard[0];payload=load(F,'raw/'+shard+'.json')
 assert f(F/'raw'/f'{shard}.json')==genseal[shard]==original['requests'][shard]['sha256']
 assert payload['source']==f(F/'src/worker.py') and payload['protocol']==original['protocol']
 assert payload['model'].endswith('/'+('Mf1' if arm=='b' else 'M1'))
 models[arm]=payload['model']
 for n,r in enumerate(payload['rows']):
  i=r['id']
  if i not in qset:continue
  k=n%7;pos=(i,arm,k);s=slots[pos]
  assert pos not in seen and r['slot']==k and s['shard']==shard and s['n']==n
  seen.add(pos)
  assert r['seed']==seeds[i][k]==int(h(f'dream-fresh-20261216|{i}|{k}')[:8],16)%2147483647
  joint=(r['seed'],r['formatted_hash'],h(compact(r['prompt_ids'])))
  assert ledger.setdefault((i,k),joint)==joint
  assert s['tokens']==len(r['token_ids']) and s['end']==r['finish']=='stop'
  assert s['sha']==r['output_hash']==h(r['text']) and len(r['text'])==s['chars']
  assert s['key']==h(i+chr(0)+r['text'].strip())
  assert r['text'].strip()
  reason='overcap' if s['chars']>2500 else 'reserved' if re.search(r'<\||\|>|</?response>|\x00',r['text'],re.I) else None
  assert reason==s['excluded']
 del payload
assert seen==set(slots) and len(ledger)==3213
valid=[z['key'] for z in slots.values() if not z['excluded']]
assert len(valid)==len(set(valid))==len(scores)==5592 and set(valid)==set(scores)
assert len(set(votes)&set(scores))==2942
assert all(set(votes[k]).issubset('YNU') for k in set(votes)&set(scores))
rows=[]
for subject,pre in zip(questions,prev,strict=True):
 i=subject['root'];row=dict(root=i,kind=subject['kind'],draws=[ledger[i,k][0] for k in range(7)])
 assert pre['row']==len(rows) and pre['kind']==row['kind']==coverage[i]['kind']
 for a in 'hb':
  t=[slots[i,a,j] for j in range(7)]
  ok=[v['key'] for v in t if v['excluded'] is None];status=ord0[i][a]
  first=max(ok,key=scores.__getitem__) if ok else None
  queue=([first] if first else [])+sorted([k for k in ok if k!=first],key=lambda k:h(f'dream-fresh-extra/{a}/{i}/{k}'))
  assert first==status['first'] and queue==status['order'] and (not ok or scores[first]==5)
  view=[]
  for u in t:
   key=u['key'];skip=u['excluded'];label=None if skip else ('?' if key not in votes else 'Y' if votes[key]==['Y','Y'] else 'N' if votes[key]==['N','N'] else 'U')
   view.append(dict(key=key,slot=u['slot'],chars=u['chars'],score=None if skip else scores[key],excluded=skip,grade=label))
  hit=next((k for k,v in enumerate(queue,1) if votes.get(v)==['Y','Y']),0)
  nread=hit or len(queue)
  assert all((v in votes)==(k<nread) for k,v in enumerate(queue))
  assert nread==subject[a]['read']==pre[a]['read'] and bool(hit)==bool(pre[a]['pass'])==bool(subject[a]['cover'])
  assert bool(hit==1)==bool(subject[a]['choose'])==bool(pre[a]['first'])
  if a=='h':assert hit==coverage[i]['got_at']
  row[a]=dict(slots=view,pick=next((v['slot'] for v in view if first==v['key']),None),cover=int(bool(hit)),passed=int(hit==1),n=len(ok),found_at=hit)
 assert sum(x['excluded']==y['excluded']==None for x,y in zip(row['h']['slots'],row['b']['slots']))==pre['both_legal_slots']
 assert min(row['h']['n'],row['b']['n'])==pre['common']
 rows.append(row)
out=dict(**head(),upstream=sources,code=f(Path(__file__)),models=models,roots=len(rows),draws=len(ledger),slot_rows=len(slots),legal=len(valid),
 grades=Counter(v['grade'] for x in rows for a in 'hb' for v in x[a]['slots'] if v['grade']),unique_keys=len(set(valid)),matched_seed_input_bytes=True,all_stopped=True,
 rows=save('checks/paired-slots.json',rows,False),withdrawn=len(risk['all_risk']))
save('checks/binding.json',out)
print('retained',len(rows),models,len(ledger),'paired inputs;',len(valid),'unique legal',out['grades'],'withdrawn',out['withdrawn'],'pins',len(sources))

