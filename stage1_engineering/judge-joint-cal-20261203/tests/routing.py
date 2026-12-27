"""The prior integer gates consume complete, role-bound, whole-stage evidence."""
import importlib.util
from pathlib import Path

gate_path = Path(__file__).resolve().parents[2] / 'judge-reference-training-20261202/src/gate.py'
spec = importlib.util.spec_from_file_location('original_science_gates', gate_path)
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)

MODELS = {'REFERENCE': ('Qwen-R','Joint-R'), 'RANKING': ('Qwen-R','Qwen-D','Joint-R'),
          'REGRESSION': ('Joint-R','archive-Qwen-D','archive-Cal-D'), 'POOL': ('Joint-R',)}
def next_stage(stage, metrics, *, complete, budget, models):
    if not complete or not budget or tuple(models) != MODELS[stage]:
        return 'INCOMPLETE'
    if stage=='REFERENCE' and not metrics['slices_complete']:
        return 'INCOMPLETE'
    if stage=='REGRESSION' and not metrics['subsets_complete']:
        return 'INCOMPLETE'
    outcome=original.route(stage, metrics=metrics)
    if outcome=='REVIEW_INDEPENDENT_CONFIRMATION_ONLY':
        return 'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    return outcome

SMOKE_FLAGS = ('original_init_hash','pristine_base_logits','all_dialogue_logits_equal','all_score_logits_equal',
               'score_post_digit_layout_bound','score_kl_only_final_row','bt_digit_decision_unchanged',
               'CE_token_mass_recomputed','dialogue_cal_trajectory_base_teacher','all_target_shifts','physical_masks','zero_mask_gradient','BT_rematerialization','only_qv_trainable',
               'finite_real_losses_gradients','frozen_base_head','complete_stress','restore_bitwise','timing_complete')

def admit_fit(protocol_frozen, data_verified, evidence):
    if not protocol_frozen:
        return 'AWAIT_MAIN_FREEZE'
    if not data_verified or not set(SMOKE_FLAGS).issubset(evidence):
        return 'INCOMPLETE'
    required={'n_dialogue','n_score','max_abs_dialogue_KL','max_abs_score_KL','max_KL_gradient_relative_L2',
              'available_headroom_bytes','charged_seconds','remaining_forecast_seconds','active_upper_seconds','fits_started'}
    if not required.issubset(evidence) or not all(evidence[k] is True for k in SMOKE_FLAGS):
        return 'INCOMPLETE'
    import math
    if not all(type(evidence[k]) in (int,float) and math.isfinite(evidence[k]) and evidence[k]>=0 for k in required):
        return 'INCOMPLETE'
    ok=(evidence['fits_started']==0 and evidence['n_dialogue']==evidence['n_score']==24 and
        evidence['max_abs_dialogue_KL']==evidence['max_abs_score_KL']==0 and
        evidence['max_KL_gradient_relative_L2']<=1e-5 and evidence['available_headroom_bytes']>=2**30 and
        evidence['charged_seconds']+evidence['remaining_forecast_seconds']+evidence['active_upper_seconds']+60<=28800)
    return 'ONE_FIT' if ok else 'INCOMPLETE'
