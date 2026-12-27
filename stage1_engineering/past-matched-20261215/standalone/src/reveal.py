import sys,os,collections
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,P,get,pin,store,sha
spec=get(S/'protocol.json')
assert get(S/'freeze.json')['sha256']==pin(S/'protocol.json')
assert spec['decision']==pin(P/'analysis/past-matched-20261215/STANDALONE.md')
for k,h in spec['files'].items():assert pin(R/k)==h
assert len(list((S/'review').glob('*/receipt.json')))==4
m=get(S/'private/map.json');codes=collections.defaultdict(list)
flags=get(R/'census/checks/orientation.json')['cap']['flags']
for n,meta in spec['packets'].items():
 f=S/'review'/n
 r=get(f/'receipt.json')
 assert r['votes']==get(S/'checks/hashes.json')[n]==pin(f/'votes.json')==pin(f/'progress.json')
 assert r['packet']==meta['sha256']==pin(f/'packet.json') and r['complete'] and r['n']==meta['n']
 votes=get(f/'votes.json');assert set(votes)==set(m[n])
 for name,v in votes.items():
  assert v[0] in 'YNUX' and len(v[0])==1 and 3<=len(v[1])<=220
  codes[tuple(m[n][name])].append(v[0])
assert len(codes)==81 and all(len(z)==2 for z in codes.values())
excluded={i for (i,t),z in codes.items() if 'X' in z}
def result(v):
 if 'X' in v:return 'risk'
 if 'U' in v:return 'uncertain'
 if len(set(v))==1:return 'yes' if v[0]=='Y' else 'no'
 return 'split'
items=[dict(idx=i,arm=t,marks=v,verdict=result(v),risk=i in excluded,group='fixed' if flags[i][0]==1 else 'flipped') for (i,t),v in sorted(codes.items())]
tabs={name:collections.Counter(r['verdict'] for r in items if r['group']==g and r['arm']==s and not r['risk']) for name,g,s in [('original_35','fixed','g'),('original_23','flipped','g'),('new_23','flipped','v')]}
cross=collections.Counter(result(codes[i,'g'])+'|'+result(codes[i,'v']) for i,v in flags.items() if v==[0,1] and i not in excluded)
store(S/'rows.json',items)
out=dict(group=tabs,joint=cross,n=81,withdrawn=sorted(excluded),code=pin(Path(__file__)),rows=pin(S/'rows.json'),scope='exploratory, first answer under frozen nearest rule per flipped-only topic, independent single-answer assessments')
store(S/'results.json',out);print(out)

