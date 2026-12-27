import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
a=load(E/'assets.json');tr=load(E/'training.json')
coef=load(SELF/'evidence/budget.json')['historical_timing']['Qwen']['regression_sec']
n=tr['views'];clock=a['public_D_mean_seconds'];steps=a['public_D_mean_generated_tokens'];positions=a['public_D_mean_physical_tokens']
cache=n*clock+coef['per_prefill_position']*(tr['sum_physical']-n*positions)
cap=cache+n*(10-steps)*coef['per_output_step']
# Explicit planning allowances, not reservations that could extend the hard cap.
judge=694*clock*1.5;smoke=1440;fixed=1260
scen={}
for label,cs in [('mean_step_prior',cache),('all_10_token_output_sensitivity',cap)]:
    overhead=cs+judge+smoke+fixed
    scen[label]=dict(cache_hours=cs/3600,fit_seconds_per_block_break_even=(28800-overhead)/1277,total_hours_by_hypothetical_fit_sec_per_block={str(k):(overhead+1277*k)/3600 for k in (8,12,16)})
put(E/'budget.json',dict(hard_A800_seconds=28800,actual_stage_A800_seconds=0,receipt_seconds_per_D_direction=clock,reference_directions=574,reference_mean_length=positions,training_mean_length=tr['sum_physical']/n,expected_cache_forwards=n,complete_fit_blocks=1277,max_two_direction_BT_forwards=n,teacher_KL_forwards=1277,student_KL_forwards=1277,KL_targets_for_planned_schedule=a['total_KL_target_tokens'],public_plus_anchors_dirs=582,pool_if_qualified_dirs=112,seconds_allowances=dict(qualified_judge_remeasurement=judge,disposable_smoke=smoke,load_IO_recovery=fixed),retention_time='unallocated; reviewed only after both gates and subject to same remaining balance',scenarios=scen,source_prior_sha256=sha(SELF/'evidence/budget.json'),storage=dict(cache_FP32_nominal_score_plus_last_bytes=n*2*152064*4,conservative_10_steps_plus_last_upper_bytes=n*11*152064*4),limits='Not a Qwen LoRA throughput or memory measurement. Derivative rematerialization adds forwards if used; measured real smoke must include it. The all-10-token sensitivity is not a runtime upper bound.'))
