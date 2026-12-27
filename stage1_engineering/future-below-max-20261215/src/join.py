"""Join sealed single-answer ballots only. Keep historical and added evidence separate."""
import collections,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,P,T,O,get,pin,sha,store
f=get(R/'freeze.json');p=get(R/'protocol.json')
assert pin(R/'protocol.json')==f['sha256']=='ab2b000be307cf1b2648494d42e713996bde8b7a372276b7cabce0deaa70d30d'
for k,h in p['pins'].items():assert pin(P/k)==h,k
ix=get(R/'checks/index.json');links=get(R/'private/map.json')
assert {d.parent.name for d in (R/'review').glob('*/receipt.json')}==set(p['packets'])
returns=[s.split() for s in (R/'logs/returns.txt').read_text().splitlines() if s.strip()]
assert len(returns)==len(dict(returns))==6
marks=collections.defaultdict(list);seals={}
for group in p['panels']:
 ids=set()
 for seat in group:
  d=R/'review'/seat;spec=p['packets'][seat];cert=get(d/'receipt.json')
  assert cert['packet']==spec['sha256']==pin(d/'packet.json') and spec==get(d/'binding.json')
  assert cert['votes']==dict(returns)[seat]==pin(d/'votes.json')==pin(d/'progress.json')
  assert cert['utc']>f['utc'] and cert['complete'] and cert['n']==spec['n']
  raw=get(d/'packet.json');votes=get(d/'votes.json');seals[seat]=cert
  assert set(links[seat])==set(votes)=={t['id'] for t in raw}
  for row in raw:
   assert set(row)=={'id','prompt','answer'}
   k=row['id'];c=links[seat][k];r=ix[c]
   assert c not in ids and sha(row['answer'])==r['answer'] and sha(row['prompt'])==r['q']
   vote,reason=votes[k];assert vote in ('Y','N','U','X') and 3<=len(reason)<=220
   marks[c].append(vote);ids.add(c)
 assert ids=={c for c,z in ix.items() if z['i'] not in p['precluded']}
store(R/'checks/seals.json',seals)
risk=set(p['precluded'])|{ix[c]['i'] for c,x in marks.items() if 'X' in x}
old=get(T/'checks/rows.json');slots=get(O/'checks/slots.json')
store(R/'checks/restricted.json',{k:dict(original=old[k],tied=[v['sha256'] for v in slots.values() if v['idx']==k],below=[v['answer'] for v in ix.values() if v['i']==k]) for k in risk})
def label(v):
 if v=='YY':return 'pass'
 if v=='NN':return 'fail'
 return 'uncertain' if 'U' in v else 'split'
dest={};by_source=collections.defaultdict(collections.Counter);by_score=collections.defaultdict(collections.Counter);whole=collections.Counter();by_gap=collections.defaultdict(collections.Counter)
for k in p['frame']:
 seq={c:''.join(marks[c]) for c,z in ix.items() if z['i']==k}
 if k in risk:dest[k]=dict(risk=True,status='withdrawn');continue
 approved=set();pos=[];t=collections.Counter()
 for c,v in seq.items():
  x=ix[c];tag=label(v);whole[tag]+=1;t[tag]+=1
  rec=x['records'];values={w[2] for w in rec};strict=all(s>x['low'] for s in values)
  for source in set(u[0] for u in rec):by_source[source][tag]+=1
  by_score[str(next(iter(values))) if len(values)==1 else 'ambiguous'][tag]+=1
  by_gap['positive' if strict else 'nonpositive'][tag]+=1
  if tag=='pass':approved.update(u[0] for u in rec)
  if strict:pos.append(c)
 kind='no_other' if not seq else 'recovered' if t['pass'] else 'undecided' if t['uncertain'] or t['split'] else 'all_failed'
 dest[k]=dict(marks=seq,risk=False,n=len(seq),status=kind,counts=t,passes_from=sorted(approved),gap_eligible=len(pos),gap_pass=sum(seq[c]=='YY' for c in pos),gap_pending=sum(seq[c] not in ('NN','YY') for c in pos))
store(R/'rows.json',dest)
safe=[x for x in dest.values() if not x['risk']];group=collections.Counter(x['status'] for x in dest.values())
print(group,whole)
tot=dict(n=len(safe),assessable=sum(v['n']>0 for v in safe),recovered=group['recovered'],pending=group['undecided'],all_exhausted=group['no_other']+group['all_failed'],above_negative_possible=sum(x['gap_eligible']>0 for x in safe),above_negative_recovered=sum(x['gap_pass']>0 for x in safe),above_negative_pending=sum(not x['gap_pass'] and x['gap_pending']>0 for x in safe))
out=dict(stage='DEVELOPMENT_ONLY_COMPLETE',protocol=pin(R/'protocol.json'),scope='Previously used development questions with all legal maximum-score answers rated NN; no source or policy selection',script=pin(Path(__file__)),rows=pin(R/'rows.json'),base=len(p['frame']),reviewed=len(marks),judgments=len(marks)*2,withdrawn=sorted(risk),questions=group,summary=tot,accepted_answers=whole['pass'],retained_answers=sum(whole.values()),answers=whole,by_source=by_source,by_score=by_score,by_gap=by_gap,qualifying_sources=collections.Counter('+'.join(v['passes_from']) for v in safe if v['passes_from']))
store(R/'summary.json',out)
print(out)
