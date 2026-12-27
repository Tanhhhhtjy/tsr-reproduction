"""Join only after all returns, veto X at question level and count same-answer agreement."""
import sys,collections,statistics
from pathlib import Path
O=Path(__file__).resolve().parents[1];sys.path.insert(0,str(O.parent/'src'))
from prepare import R,A,put,get,pin,sha
from measure import verdict,paired
spec=get(O/'protocol.json');freeze=get(O/'freeze.json')
assert pin(O/'protocol.json')==freeze['sha256']=='dafb8afa4288d2654b6b63971b59fe6ef6ff50bff62b79d6c5f97b73631b024e'
assert pin(A/'OPTIONS.md')==spec['decision']
for k,h in spec['bindings'].items():assert pin(R/k)==h
assert {p.parent.name for p in (O/'review').glob('*/receipt.json')}==set(spec['packets'])
hashes=[t.split() for t in (O/'logs/returns.txt').read_text().splitlines() if t.strip()]
assert set(dict(hashes))==set(spec['packets']) and len(hashes)==12
index=get(O/'checks/slots.json');links=get(O/'private/map.json')
digest={i:v['q'] for i,v in get(R/'checks/rows.json').items()}
marks=collections.defaultdict(list);seals={}
for team in spec['teams']:
 done=set()
 for seat in team:
  f=O/'review'/seat;meta=spec['packets'][seat];r=get(f/'receipt.json')
  assert r['complete'] and r['utc']>freeze['utc'] and r['n']==meta['n']
  assert r['packet']==pin(f/'packet.json')==meta['sha256']
  assert r['votes']==dict(hashes)[seat]==pin(f/'votes.json')==pin(f/'progress.json')
  assert get(f/'binding.json')==meta
  ballots=get(f/'votes.json');raw=get(f/'packet.json')
  assert set(links[seat])=={x['id'] for x in raw}==set(ballots)
  assert max(collections.Counter(x['prompt'] for x in raw).values())<=2
  for x in raw:
   assert set(x)=={'prompt','answer','id'}
   i,c=links[seat][x['id']]
   assert index[c]['idx']==i and digest[i]==sha(x['prompt']) and index[c]['sha256']==sha(x['answer']) and c not in done
   tag,msg=ballots[x['id']];assert tag in list('YNUX') and 3<=len(msg)<=220
   marks[c].append(tag);done.add(c)
  seals[seat]=r
 assert done==set(index)
put(O/'checks/seals.json',seals)
items=collections.defaultdict(dict)
for c,(a,b) in marks.items():items[index[c]['idx']][c]=a+b
assert len(items)==35
out={};restricted={};tally=collections.Counter();by_model=collections.defaultdict(collections.Counter)
for i,mm in items.items():
 count=collections.Counter(verdict(v) for v in mm.values());risk=bool(count['X'])
 if risk:
  restricted[i]=dict(known=get(R/'checks/rows.json')[i],options=[index[c]['sha256'] for c in mm])
  out[i]=dict(marks=mm,risk=True);continue
 tally+=count
 yy=[c for c in mm if mm[c]=='YY']
 found=set()
 for c,t in mm.items():
  for source in index[c]['slots']:
   by_model[source][verdict(t)]+=1
   if t=='YY':found.add(source)
 classification='one' if len(yy)==1 else 'multiple' if len(yy)>1 else 'uncertain' if count['S']+count['U'] else 'all_N'
 out[i]=dict(marks=mm,risk=False,group=classification,sources=sorted(found),yy=len(yy),n=len(mm),p=len(yy)/(len(mm)+2),potential=len(yy)>0)
put(O/'rows.json',out);put(O/'checks/restricted.json',restricted)
a=[v for v in out.values() if not v['risk']]
src=collections.Counter('+'.join(t['sources']) or 'none' for t in a)
group=collections.Counter(t['group'] for t in a)
covered=sum(t['potential'] for t in a);net=sum(t['p'] for t in a)
first=get(R/'rows.json');joint=collections.Counter(v['pair'] for k,v in first.items() if not v['risk'] and k not in restricted)
assert joint['NN']==len(a)
result=dict(type='exploratory_post_hoc_only',protocol=pin(O/'protocol.json'),code=pin(Path(__file__)),rows=pin(O/'rows.json'),initial=35,withdrawn=sorted(restricted),kept=len(a),n_candidates=len(marks),n_seats=12,votes=2*len(marks),retained_candidates=sum(t['n'] for t in a),verdicts=tally,source_answers=by_model,topics=group,source_coverage=src,any_good=covered,uniform_expected=net,topic_mean=net/len(a) if a else None,option_level_safety_sensitivity=joint,ledger=dict(training_steps=0,external_api=0,new_generations=0,gpu_seconds=0,first=freeze['utc'],last=max(x['utc'] for x in seals.values()),review_independence='same-family'))
put(O/'results.json',result)
print(result)

