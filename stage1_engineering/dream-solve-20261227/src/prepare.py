import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
plan();env()
assert not (S/'summary.json').exists() and not list((R/'raw').iterdir())
tok=loadtok();assert tok.eos_token_id==128001
s=source('inputs/definition.json')['system']
ctrl=source('private/controls.json')
src_pre=source('checks/preflight.json')
a=check_assets()
assert old(T,'inputs/template.json')['system']==s
assert source('checks/sha-assets.json')['verified']
for k,(v,*_)in a['files'].items():assert source('checks/sha-assets.json')['assets'][k]==v
old(T,'src/worker.py',False)
assert old(T,'src/threads.py',False).read_bytes()==(R/'src/threads.py').read_bytes()
known={digest(canon(r['ids']))for r in old(T,'inputs/jobs.json').values()}
prior=old(Q,'inputs/sequences.json')
for h in old(Q,'inputs/flips.json').values():
 for w in h.values():
  for patch in w.values():
   for k in ['full','blind']:
    row=prior[patch[k]['uid']];assert row['phase']=='control'
    known.add(digest(canon(row['ids'])))
known.update(hash1 for z in source('inputs/F.json').values() for hash1 in z['physical'])
d={};map0={};qs=set()
for name,u in ctrl.items():
 keys=[]
 for q in u['questions']:
  msg=[dict(role='system',content=s),dict(role='user',content=q)]
  ids=tok.encode(tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True))
  assert tok.decode(ids)==f'<|begin_of_text|><|system|>\n{s}<|end_of_text|>\n<|user|>\n{q}<|end_of_text|>\n<|assistant|>\n'
  uid=digest(canon(ids))
  assert uid not in d and uid not in known and q not in qs and len(ids)<256
  keys.append(uid);d[uid]=dict(ids=ids,cap=64);qs.add(q)
 a,b=(d[k]['ids']for k in keys)
 assert sum(x!=y for x,y in zip(a,b,strict=True))==1
 map0[name]=keys
assert len(qs)==len(d)==128
save('private/key.json',map0);save('inputs/jobs.json',d);save('checks/assets.json',check_assets())
save('checks/preflight.json',dict(origin=pins,old_distinct=len(known),collisions=0,ok=True,inputs=len(d),max_positions=max(len(x['ids'])for x in d.values())+64,raw_empty=True,signal_metrics_absent=True,utc=now()))
print(len(d),len(known))
