"""Closed archival bound. Nothing is selected for training."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
files={p.stem:sha(p)for p in sorted((R/'checks').glob('*.json'))}
assert files['lock']=='84cc8f58494c8b2f6c8c65c75c0dd2d8bffb2ee38653ab636052f082ec95f6a4'
assert get('checks/fixtures.json')['passed']
b=get('checks/binding.json');l=get('checks/lock.json');m=get('checks/limits.json');c=get('checks/recount.json');d=get('checks/paired.json');v=get('checks/duels-audit.json')
assert all(z['verified'] for z in [b,c,d,v]) and l['independent']
s=m['results']
assert m['lock']==files['lock'] and s==c['recomputed'] and c['limits']==files['limits']
assert v['bound']==files['paired'] and v['states']==l['number']['nonempty_thermal_states']
assert not any(s['pass_by_unique_chosen'].values())
assert s['per_question_T_upper']+s['diagnostics']['no_Y_for_any_T']==s['has_Y']
assert v['checks']['lost_by_dom']<=v['checks']['lost_strict']<=c['components']['good_unreachable']
assert d['results']['maxima'][-1]==s['Y_and_R_N_137']['range'][1]
decision='NO_TEMPERATURE_ONLY_REPAIR'
h=save('summary.json',dict(route=decision,verified=True,scope='archival finite-sample boundary only, no deployable parameter selected',current_only=True,model='tsr-stage1-a800-rebuild-20261119T095410Z M1 / J1 scoring',binding=b['assay'],certificate=l['number'],pointwise=s,decomposition=c['components'],posthoc_only=d['results'],proof=files))
w=record('resource-ledger.json',dict(first_binding_utc=b['utc'],geometry_locked_utc=l['utc'],cuda_visible='',gpu_seconds=0,external_calls=0,generations=0,judge_queries=0,training_steps=0,ballots_requested=0,USD=0,mode='CPU metadata and stored numeric outputs; no custom runtime',raw_archived_logits=818,reused_direct_duels=155,historical_timing_charged=False))
record('progress.json',dict(complete=True,route=decision,summary=h,resources=w,queued=False))
print(decision,h)
