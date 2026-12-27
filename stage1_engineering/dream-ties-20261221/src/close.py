"""Seal counts, not raw answers. Does not change launch pins or the preceding decision."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
d=protocol()
l=local('resource-ledger.json')
stats=local('checks/stats.json')
i=local('checks/independent.json')
assert i['checked'] and i['route']==stats['route'] and i['stats']==hfile(R/'checks/stats.json')
pre=local('checks/reserve.json')['summary']
o=local('checks/order.json')['result']
b=local('checks/bounds.json')['counts']
assert local('checks/reserve-independent.json')['verified'] and local('checks/bounds-independent.json')['verified']
assert local('checks/disputes-independent.json')['pass_all']
dec=local('checks/disputes.json')['endpoints']
runtime=dict(rows=i['raw_rows'],seconds=l['seconds'],hours=l['hours'],gpu=l['leases'][-1]['uuid'],lease_count=len(l['leases']),peak=local('run/counter.json'),model=local('checks/assets.json')['run'],training=0,additional_external_requests=0,new_reviewers=0,generated_texts=0,seed=42,repeats=1)
note=dict(route=i['route'],protocol=i['protocol'],runtime=runtime,diagnostic_only=True,training_or_promotion=False,controls={k:v for k,v in stats['controls'].items() if k!='order'},sources=local('checks/binding.json')['counts'], first_pass=pre['all']['first'],all_full=b['all5']['n'],
 second_seat={k:{j:x[j] for j in ['n','first','only_later','only_same','both_extra','neither','coverage_next','coverage_alt','delta','ci','exact2']} for k,x in pre.items() if k in ['all','full']},
 observed_order={k:{j:x[j] for j in ['later_added_already_current','later_added_nowhere_current','marginal_later_vs_prefix']} for k,x in o.items()},
 disputes={k:{j:x['endpoints'][j] for j in ['delta','also_found','extra_supply']} for k,x in dec.items()},direct=local('checks/bounds-independent.json')['checks'],
 evidence={k:hfile(R/k) for k in ['checks/stats.json','checks/independent.json','checks/vote-rows.json','checks/bounds.json','checks/bounds-independent.json','checks/reserve.json','checks/reserve-independent.json','checks/disputes.json','checks/disputes-independent.json','checks/order.json','checks/binding.json','raw/read.json','resource-ledger.json','protocol.json']})
if stats['scores_available']:
 note.update(criteria=stats['criteria'],observation=stats['health'],selection=stats['article'],known_good_bad=stats['comparisons'],fixed_two={a:stats['extra'][a] for a in ['all','near']})
write('summary.json',note)
if local('progress.json')['stage']!='DONE':
 progress('DONE',route=i['route'],gpu_seconds=l['seconds'],allocated_now=0,counts=runtime['rows'],next='no new measurement',summary=hfile(R/'summary.json'))
print(note['route'],hfile(R/'summary.json'),runtime['hours'],'GPU hours')

