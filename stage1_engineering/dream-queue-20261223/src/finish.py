"""Machine decision with full references, no further task dispatch."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
files={k:sha(R/'checks'/(k+'.json'))for k in ('binding','decks','fixtures','metrics','matched-rows','recount','global','volume')}
m=get('checks/metrics.json')['summary'];q=get('checks/recount.json');r=get('checks/global.json');v=get('checks/volume.json');b=get('checks/binding.json')
assert q['verified']and q['result']==files['metrics'] and q['rows']==files['matched-rows']
assert r['verified']and v['verified']and b['verified']
assert get('checks/fixtures.json')['exhaustive_single']==508
assert m['primary']['H']['dual']==311 and m['all_orders']['max_dual']==311
assert not m['independent_study_eligible'] and all(not m['primary'][k]['paired']['supported']for k in ('HT','TH'))
assert r['base_read']==m['primary']['H']['reads'] and all(abs(r['predefined'][k]['mean']['value']-v['checks']['global'][k]['dual'])<1e-9 for k in ('HT','TH'))
assert all(v['checks'][which][k]['chars']>v['checks']['matched']['H']['chars']for which in ('matched','seven','global')for k in ('HT','TH'))
for p in ('h','b'):assert v['prior_generation'][p]['slots']==3213
h=save('summary.json',dict(route=m['route'],verified=True,development_only=True,no_new_judge=True,
 primary=m['primary'],curves=m['curve'],sensitivity=m['sensitivity'],actions=m['all_orders'],unit_per_single=128,
 ancillary=dict(equal_total=r['predefined'],equal_total_envelope=r['envelope'],backfill=r['backfill'],generation_history=v['prior_generation'],volume=v['checks']),
 proof=files))
c=record('resource-ledger.json',dict(first_binding=b['utc'],cuda_visible='',gpu_seconds=0,external_calls=0,generations=0,judge_queries=0,training_steps=0,ballots_requested=0,USD=0,mode='historical CPU receipts only',historical_answers=5592,eligible_reviewed=2942,historical_active_votes=5884))
record('progress.json',dict(complete=True,route=m['route'],summary=h,resources=c,queued=False))
print('verified',m['route'],h)

