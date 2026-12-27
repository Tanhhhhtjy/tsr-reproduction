"""Summarize verifier receipts without treating a successful small smoke as whole-pool eligibility."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,ENG,DEC,load,dump,sha,progress,pin

def main():
    a=load(OUT/'checks/data.json');ind=load(OUT/'checks/data-independent.json')
    gpu=load(OUT/'checks/smoke-step.json');restore=load(OUT/'checks/recovery.json');raw=load(OUT/'checks/independent-smoke.json')
    assert raw['verified'] and gpu['passed'] and restore['passed'] and ind['verified']
    assert a['views']==29876 and a['pairs']==14938 and ind['all_within_cap']==a['all_pairs_within_cap']
    assert len(a['interior_special_tokens'])==0
    ok=ind['all_within_cap']
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    assert all('returncode' in l for l in leases)
    prior=load(ENG/'judge-genrft-20261126/stage0/summary.json')['cumulative_gpu_hours'];hours=sum(l['hours'] for l in leases)
    assert prior+hours<=40
    pins=load(OUT/'inputs/execution.json')
    for p,d in pins['sources'].items():pin(p,d)
    preflight='passed_pending_owner_acceptance' if ok else 'blocked_full_pool_exceeds_max4096'
    state=dict(status=preflight,preflight_complete=True,preflight_passed=ok,eligible_for_formal_fit=ok,formal_fit_authorized=False,
               formal_fits_started=0,formal_steps=0,disposable_smoke_updates=1,external_api_calls=0,external_api_cost_usd=0)
    gates=dict(source_decontamination_and_hashes=True,exact_mirrors=True,target_tokens_and_EOS=True,all_sequences_fit_4096=ok,
               tokenizer_truncation_disabled=True,B0_full_vocab_KL_zero=True,finite_gradient=True,smoke_peak_and_restore=True,
               independent_CPU_loss_reconstruction=True)
    summary=dict(**state,gates=gates,frame=dict(pairs=a['pairs'],views=a['views'],all_sources_checked=True,cap=a['cap'],
                 over_cap_pairs=a['over_cap_pairs'],over_cap_views=a['over_cap_directions'],both_over=a['both_directions_over'],
                 within_cap_pairs=a['within_cap_pairs'],oversize_by_winner_band=a['over_cap_by_band'],lengths=a['token_lengths'],
                 min_over=a['min_over'],single_bare_candidate_already_exceeds_4096_among_AB_over=ind['pairs_with_single_unwrapped_response_already_over_cap_among_AB_over'],
                 max_case=ind['longest_sequence'],truncated=0,removed_from_frame=0,answer_token_ids=a['token_ids'],EOS=a['EOS']),
             smoke=dict(optimizer_steps=1,blocks=1,judgment_views=8,distinct_pairs=4,block_CE_weight=.8,replay_KL_weight=.2,
                 vocab=gpu['replay_vocab'],replay_target_tokens=gpu['replay_target_tokens'],initial_KL=raw['initial_KL'],
                 init_delta_logits=gpu['initial_max_abs_logits'],initial_KL_logit_grad_max=gpu['initial_replay']['logit_gradient_max_abs'],
                 post_step_KL=raw['post_step_forward_KL'],preclip_gradient_norm=gpu['preclip_grad']['norm'],
                 long_context_test=gpu['stress'],allocated_peak_GiB=gpu['peak_GiB'],reserved_peak_GiB=gpu['reserved_GiB'],
                 recovery=restore,block_seconds=gpu['block_wall_s'],node=gpu['node'],gpu_uuid=gpu['gpu_uuid']),
             frozen_decision_sha256=sha(DEC),new_gpu_hours=hours,cumulative_gpu_hours=prior+hours,
             implementation_choices=dict(system_prompt_hash=sha(OUT/'src/render.py'),prompt_text=a['system_prompt'],
                 smoke_block='4 real in-cap benign pairs, 2 orderings per pair, 1 natural B0 replay; separate 4092-token memory probe; smoke cursor only',
                 replay_rule=a['replay_policy'],planned_blocks=a['formal_schedule_blocks'],last_block_pairs=a['last_block_independent_pairs']),
             next_action=('主控验收后另行授权' if ok else '主控须裁定全量冻结样本与4096上限的冲突；保留原池与原D0。'),
             evidence={str(p.relative_to(OUT)):sha(p) for sub in ('inputs','checks','logs','raw','leases','src') for p in sorted((OUT/sub).glob('*')) if p.is_file()})
    dump(OUT/'summary.json',summary)
    dump(OUT/'status.json',dict(**state,summary_sha256=sha(OUT/'summary.json'),gates=gates))
    progress('preflight_complete',preflight_passed=ok,status_sha256=sha(OUT/'status.json'))
if __name__=='__main__':main()
