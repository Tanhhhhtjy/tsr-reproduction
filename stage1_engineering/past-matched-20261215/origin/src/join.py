"""Aggregate sealed isolated responses. No body or reason exported."""
from pathlib import Path
import sys,collections
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,P,get,pin,store,sha
spec=get(S/'protocol.json')
assert get(S/'freeze.json')['sha256']==pin(S/'protocol.json')
assert spec['decision']==pin(P/'analysis/past-matched-20261215/ORIGIN.md')
for k,h in spec['files'].items():assert pin(R/k)==h
seats=set(spec['packets'])
assert {p.parent.name for p in (S/'review').glob('*/receipt.json')}==seats
m=get(S/'private/map.json')
hashes=[l.split() for l in (S/'logs/returns.txt').read_text().splitlines() if l.strip()]
assert set(dict(hashes))==seats and len(hashes)==8
panels=[]
for panel in spec['panels']:
 z={}
 for n in panel:
  meta=spec['packets'][n];d=S/'review'/n;r=get(d/'receipt.json');ballot=get(d/'votes.json')
  assert r['complete'] and r['utc']>get(S/'freeze.json')['utc']
  assert r['packet']==pin(d/'packet.json')==meta['sha256'] and r['n']==meta['n']
  assert r['votes']==dict(hashes)[n]==pin(d/'votes.json')==pin(d/'progress.json')
  assert set(ballot)==set(m[n])=={t['id'] for t in get(d/'packet.json')}
  for slot,(code,reason) in ballot.items():
   assert code in ['Y','N','X','U'] and 3<=len(reason)<=220
   k=tuple(m[n][slot]);assert k not in z
   z[k]=code
 panels.append(z)
assert len(panels[0])==238 and panels[0].keys()==panels[1].keys()
codes={k:''.join(z[k] for z in panels) for k in panels[0]}
bad={i for (i,c),v in codes.items() if 'X' in v}
base={t['idx']:t['verdict'] for t in get(R/'standalone/rows.json') if t['group']=='fixed' and not t['risk'] and t['verdict'] in ['yes','no']}
index=get(S/'checks/index.json')
assert base.keys()==index.keys()
other={}
for i in base:
 ans={c:codes[i,c] for c in index[i]}
 wins=[c for c,v in ans.items() if c!='g' and v=='YY']
 seen={a for c in wins for a in index[i][c]['source']}
 other[i]=dict(initial=base[i],marks=ans,original=ans['g'],available=len(ans)-1,alternatives_YY=len(wins),sources=sorted(seen),risk=i in bad)
store(S/'rows.json',other)
neg=[v for v in other.values() if v['initial']=='no' and not v['risk']]
def fv(x):return 'NN' if x=='NN' else 'YY' if x=='YY' else 'U_present' if 'U' in x else 'split'
counts={group:collections.Counter(fv(v['original']) for v in other.values() if v['initial']==group and not v['risk']) for group in ('no','yes')}
out=dict(inputs=pin(S/'protocol.json'),ballots=len(codes)*2,reviewers=8,code=pin(Path(__file__)),rows=pin(S/'rows.json'),withdrawn=sorted(bad),original_retest=counts,n_before=18,n_remaining=len(neg),with_pool=sum(v['available']>0 for v in neg),n_alternatives=sum(v['available'] for v in neg),votes_alternatives=collections.Counter(fv(v) for i in neg for c,v in i['marks'].items() if c!='g'),primary=sum(v['original']=='NN' and v['alternatives_YY']>0 for v in neg),secondary=sum(v['alternatives_YY']>0 for v in neg),by_original=collections.Counter(fv(v['original']) for v in neg if v['alternatives_YY']>0),single=sum(v['alternatives_YY']==1 for v in neg),multiple=sum(v['alternatives_YY']>1 for v in neg),sources=collections.Counter('+'.join(v['sources']) or 'none' for v in neg),primary_by_source=collections.Counter('+'.join(v['sources']) for v in neg if v['original']=='NN' and v['sources']))
store(S/'results.json',out);print(out)
