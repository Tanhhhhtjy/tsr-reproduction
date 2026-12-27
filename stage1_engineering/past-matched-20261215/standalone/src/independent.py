from pathlib import Path
import json,hashlib,collections,os
S=Path(__file__).resolve().parents[1];C=S.parent/'census';os.umask(0o077)
get=lambda f:json.loads(f.read_bytes())
digest=lambda t:hashlib.sha256(t.encode() if type(t)==str else t).hexdigest()
meta=get(C/'checks/inventory.json')
old=get(C/'rows.json')
indices={};cases={};expected={}
for i,t in old.items():
 if t['risk']:continue
 entries=[(k,x) for k,x in t['items'].items() if max(x['length'],x['L'])<=2500]
 has=any(v['left']==v['right']==1 for k,v in entries)
 choices=[(abs(x['delta']),min(meta[i]['candidates'][k]['occurrences']),k) for k,x in entries if x['left']==x['right']==-1]
 if not (has or choices):continue
 q=meta[i]['q'];w=meta[i]['chosen']
 expected[q,w]=(i,'g');indices[i]='original_35' if has else 'original_23'
 if not has:
  cid=min(choices)[-1]
  expected[q,meta[i]['candidates'][cid]['text_hash']]=(i,'v')
assert len(expected)==81 and len(indices)==58
for f in (S/'review').glob('*/packet.json'):
 packet=get(f);assert len(set(t['prompt'] for t in packet))==len(packet)
 votes=get(f.parent/'votes.json')
 assert digest((f.parent/'votes.json').read_bytes())==get(S/'checks/hashes.json')[f.parent.name]
 for x in packet:
  assert set(x)=={'id','prompt','answer'}
  key=expected[digest(x['prompt']),digest(x['answer'])]
  cases.setdefault(key,[]).append(votes[x['id']][0])
assert len(cases)==81 and all(len(c)==2 for c in cases.values())
res=get(S/'results.json');dropped={i for (i,k),v in cases.items() if 'X' in v}
assert sorted(dropped)==res['withdrawn']
tab=collections.defaultdict(collections.Counter)
d={}
for k,t in cases.items():
 if k[0] in dropped:continue
 v={'YY':'yes','NN':'no','NY':'split'}.get(''.join(sorted(t)),'uncertain')
 d[k]=v
 tab[indices[k[0]] if k[1]=='g' else 'new_23'][v]+=1
assert tab==res['group']
m=collections.Counter(d[i,'g']+'|'+d[i,'v'] for i in indices if (i,'v') in d)
assert m==res['joint']
f=S/'checks/recomputed.json'
data=dict(passed=True,n=81,votes=162,questions=58,by_treatment=tab,transition=m,verified_by_text=True,sha=digest((S/'results.json').read_bytes()),code=digest(Path(__file__).read_bytes()))
if f.exists():assert get(f)==data
else:f.write_text(json.dumps(data,indent=1,sort_keys=True)+'\n')
print('81 single answers, 162 verdicts checked')

