from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from assess import flat
freeze()
for bad in ('{"a":true,"a":false}','{"a":1}','{"b":"pass"}'):
 try:json.loads(bad,object_pairs_hook=flat)
 except ValueError:pass
 else:raise AssertionError()
assert json.loads('{"1":false,"a":true}',object_pairs_hook=flat)=={'1':False,'a':True}
c=read('checks/budget.json');e=read('checks/audit.json');f=read('checks/bounds.json')
u=read('checks/display.json')
for name in ['audit','binding','bounds']:
 for k,h in read('checks/'+name+'.json')['inputs'].items():bind(P/k,h)
assert sha(R/'index.html')==u['page'] and u['grid']==e['profiles']and e['complete']
assert f['proof']==sha(R/'checks/reachable.json')
tests=read('checks/tests.json')
s=save('summary.json',dict(scope='development planning only',route='NO_WARNING_ONLY_QUEUE',not_tested='new checker',data=c['meta'],pattern=c['blocks'],bounds=f['limits'],guard=c['boundary'],last_integer=c['last_integer'],counts=e['tables'],test_cases=tests['n_cases'],archive_inputs=len(pins),new_tested_policy=False,prior_rule_unchanged=True,files={p.stem:sha(p)for p in (R/'checks').glob('*.json')},code={p.name:sha(p)for p in (R/'src').glob('*')if p.is_file()and p.name not in ('seal.py','check.sh')}))
g=save('resource-ledger.json',dict(mode='CPU only, standard library and archive indices; no inference',GPU_seconds=0,training_steps=0,new_answers=0,new_votes=0,API_calls=0,USD=0,python=sys.version.split()[0],safety_retained=459,excluded=21))
print(save('progress.json',dict(complete=True,active=[],pending=[],route='NO_WARNING_ONLY_QUEUE',summary=s,ledger=g)),len(pins))

