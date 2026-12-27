from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
decision()
a=get('checks/bounds.json');b=get('checks/recount.json');c=get('checks/contrast.json')
assert b['input']==sha(R/'checks/bounds.json') and b['verified'] and c['verified'] and c['lock']==sha(R/'checks/reduced-lock.json')
assert a['selection_seal']==sha(R/'checks/lock.json')
bi=get('checks/binding.json')
gr=a['results']['primary'];g=gr['by']['union']
assert g['any']['per_question']['Y']==gr['inventory']['Y']==81
assert g['any']['joint_max']['Y']==61 and g['any']['pessimistic_F_with_Rcap']==0
assert g['updates']['joint_max']['Y']==gr['control']['M1_body']['Y']
assert g['any']['nominal_all']==50 and gr['by']['full_sum']['any']['nominal_all']==50 and a['results']['uncut']['by']['union']['any']['nominal_all']==0
assert c['results']['primary']['without_Mf1']['union']['Y']==56
controls={k:sha(R/'checks'/(k+'.json')) for k in ['bounds','recount','contrast','lock','reduced-lock','vectors','binding','fans','toy']}
route='STOP_GLOBAL_WEIGHT_SEARCH_ON_THIS_ARCHIVE'
meta=dict(route=route,development_only=True,selection_rule_selected=False,no_new_inference=True,known_biases=['same_family_AI_reviews','development_selected_score_ties','temporary_training_overlap','selectively_observed_direct_pairs','observed_scores_exact_only_to_archived_precision'],panel=a['results'],posthoc_subfamilies=c['results'],proofs=controls,near_limit=b['legacy_sensitivity'],verified=True)
s=save('summary.json',meta)
cost=record('resource-ledger.json',dict(start=bi['utc'],start_bound='time of numeric binding receipt, later than initial file preparation',cuda_visible_devices='',computation='CPU only. Isolated Python, no compute reservation.',gpu_seconds=0,model_calls=0,external_calls=0,review_calls=0,updates=0,new_generations=0,USD=0,raw_timing_sources=['logs/layout.log','logs/confirm.log'],archived_scalars=bi['counts'],early_development_logs=['logs/toy.log','logs/toy-fixed.log'],resolution='Only the fixtures changed. Prior geometry reused without modifications. Final guard suite in logs/toy-guards.log.'))
record('progress.json',dict(stage='analysis_complete',route=route,summary=s,resource=cost,next_step='No queued tuning or training',model_running=False))
print(route, s, cost)

