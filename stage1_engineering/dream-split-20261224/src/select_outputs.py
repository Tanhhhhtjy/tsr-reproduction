import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
from readout import extract,designation,tests
def select():
 tests();doc=protocol()
 s=read('checks/output-seal.json')
 assert s['outputs']==sha(R/'raw/outputs.json') and s['ledger']==sha(R/'resource-ledger.json')
 raw=read('raw/outputs.json')
 assert s['protocol']==raw['protocol']==sha(R/'protocol.json')
 jobs=read('inputs/jobs.json')
 assert raw['jobs']==sha(R/'inputs/jobs.json')
 out={r['uid']:r for r in raw['rows']}
 assert len(out)==len(raw['rows'])==256 and set(out)==set(jobs)
 def take(uid,keys):
  r=out[uid];assert r['hash']==digest(r['text']) and r['cap']==jobs[uid]['cap']
  return extract(r['text'],keys,r['finish'])
 picks=[]
 for src in read('inputs/routes.json'):
  answers=src['candidates']
  for x in src['worlds']:
   z=x['combined']
   full,how=take(z,src['order'])
   partial={k:take(u,[k])for k,u in x['split'].items()}
   merged={k:v[0][k]for k,v in partial.items()}
   item=dict(source=src['source'],combined=z)
   for name,t,modes in [('joint',full,[how]),('split',merged,[v[1]for v in partial.values()])]:
    item[name]=dict(pred=t,index=designation(answers,t),readable=None not in t.values(),modes=modes)
   picks.append(item)
 assert len(picks)==128
 key=save('checks/picks.json',picks)
 path='checks/pick-seal.json'
 if not (R/path).exists():
  save(path,dict(outputs=s['outputs'],picks=key,implementation=sha(Path(__file__)),time=now()))
 assert read(path)['picks']==key
if __name__=='__main__':select()
