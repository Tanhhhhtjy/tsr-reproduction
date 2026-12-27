import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
cfg=protocol(); d=R.parent; gate=read(d/'checks/allow.json')
assert gate['safety_ok'] and hfile(d/'raw/notes.json')==gate['source']
assert gate['seals']==hfile(d/'checks/audit-seals.json')
assert hfile(d/'raw/answers.json')==read(d/'checks/answers-seal.json')['answers']
assert read(d/'checks/answers-tokens.json')['n_verified']==gate['requests']
frame=read(d/'inputs/frame.json');jobs=[]
for x in read(d/'raw/notes.json')['rows']:
 i=x['id']
 if i in gate['excluded'] or x['finish']=='stop':continue
 assert x['finish']=='length' and len(x['token_ids'])==128
 q=cfg['answers']['template'].format(q=frame[i]['q'],note=x['text'])
 assert frame[i]['draft'] not in q
 jobs.append(dict(id=i,slot=x['slot'],q=q,seed=seed(i,0)))
jobs.sort(key=lambda r:digest('answer|'+r['id']+'|'+r['slot']))
write(R/'inputs/answers.json',jobs)
write(R/'checks/allow.json',dict(safety_ok=True,source=gate['source'],seals=gate['seals'],requests=len(jobs),reused=gate['requests']-len(jobs),jobs=hfile(R/'inputs/answers.json'),utc=utc(),script=hfile(Path(__file__))))
print('additional answers',len(jobs))
