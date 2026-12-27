"""Bind known approval positions and recover only aggregate votes for eligible, previously opened decks."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
a=fjson('checks/ballots');f=fjson('checks/independent-all');prior=fjson('checks/preblind')
assert f['complete']and f['final_n']==459 and prior['complete']
ban=set(a['all_risk']);assert len(ban)==21
def link(p,q):
 t=fjson(p);assert sha(F/(p+'.json'))==q
 return t
choices=link('run/order',prior['order']);votes=link('run/votes',a['vote_map'])
walk=link('run/walk',a['walk'])['visited']
scores={z['key']:z['score']for z in link('run/scores',prior['ratings']) if z['root']not in ban}
y=old('ties','checks/reserve.json')
print(y['summary']['all']['ceiling_at_seven'])
meta=old('ties','checks/reserve-rows.json')
assert sha(groups['ties'][0]/'checks/reserve-rows.json')==y['rows']
q=old('linked','checks/remainder.json');r=old('linked','checks/remainder-rows.json')
assert q['rows_sha']==sha(groups['linked'][0]/'checks/remainder-rows.json')
rank={t['id']:t for t in r}
assert set(rank)=={t['root']for t in meta}==set(choices)-ban
seen=set();out=[];counts=Counter();category=Counter()
for item in sorted(meta,key=lambda t:t['root']):
 key=item['root'];tag=rank[key]
 z={'hash':hsh(key),'kind':item['kind']}
 for arm,field in [('h','H'),('b','T')]:
  seq=choices[key][arm]['order'];visited=walk[key][arm]
  assert not set(seq)&seen and len(set(seq))==len(seq)<=7
  seen.update(seq)
  assert 0<=len(visited)<=len(seq) and seq[:len(visited)]==visited
  assert seq[1:]==sorted(seq[1:],key=lambda k:hsh('dream-fresh-extra/'+arm+'/'+key+'/'+k))
  assert all(s in votes for s in visited) and all(s not in votes for s in seq[len(visited):])
  assert all(len(votes[s])==2 and set(votes[s])<=set('YNU')for s in visited)
  count=[votes[t].count('Y')for t in visited];ok=bool(count)and count[-1]==2
  assert 2 not in count[:-1]and (ok or len(count)==len(seq))
  assert not seq or scores[seq[0]]==5
  assert tag[arm]==(len(count)if ok else 99)
  if field=='H':assert (item['got_at']or 99)==tag[arm] and item['n_available']==len(seq)
  # No text, identity-to-grade linkage outside the archive, or original IDs in new outputs.
  z[field]=dict(n=len(seq),flags=count,first_ok=len(count)if ok else 0,all5=all(scores[s]==5 for s in seq))
  counts[field+'_read']+=len(count);counts[field+'_approved']+=int(ok);counts[field+'_available']+=len(seq)
  category.update(''.join(votes[s])for s in visited)
 out.append(z)
assert len(out)==len(set(x['hash'] for x in out))==459
assert seen==set(scores)and len(seen)==5592
assert counts==dict(H_read=1553,H_approved=311,H_available=2938,T_read=1389,T_approved=290,T_available=2654)
hh=save('checks/decks.json',out)
record('checks/binding.json',dict(verified=True,decks=hh,counts=counts,category=category,files=used,
 known=dict(H=y['summary']['all']['ceiling_at_seven']['cumulative'],both=q['total']['at_most'],H_checks=y['summary']['all']['checks_by_stage'])))
print(len(out),hh,dict(counts),dict(category))

