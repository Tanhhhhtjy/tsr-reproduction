"""Reason trace for a previously rated code example. No execution of candidate code, no votes added."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,T,O,get,sha,pin,store
i='1791';q=get(T/'checks/rows.json')[i]['q']
assert get(R/'checks/extent.json')['rows'][i]['full']
items={}
for stage,d in [('chosen',T),('max',O),('lower',R)]:
 for f in sorted((d/'review').glob('*/packet.json')):
  for x in get(f):
   if sha(x['prompt'])!=q:continue
   assert 'SSSSSSFreeWifi' in x['prompt'] and 'SFreeWifi' in x['prompt']
   v=get(f.parent/'votes.json')[x['id']]
   assert v[0]=='N'
   items.setdefault(sha(x['answer']),[]).append(dict(stage=stage,seat=f.parent.name,id=x['id'],reason_hash=sha(v[1])))
assert len(items)==14 and all(len(x)==2 for x in items.values())
log=dict(idx=i,prompt_hash=q,counts=collections.Counter(x[0]['stage'] for x in items.values()),bindings=items,code=pin(Path(__file__)),candidate_code_executed=False)
store(R/'checks/example.json',log)
print('example 1791',log['counts'],len(items),'answers verified, all NN')
