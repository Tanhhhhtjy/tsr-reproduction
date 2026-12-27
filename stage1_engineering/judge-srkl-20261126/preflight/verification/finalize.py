"""Collect the completed checks and hash the evidence. Does not run any model."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from workspace import B, OUT, dump, load, pin, progress, sha

def main():
    data=load(OUT/'checks/data.json')
    human=load(OUT/'checks/data-independent.json')
    step=load(OUT/'checks/smoke-step.json')
    restored=load(OUT/'checks/recovery.json')
    independent=load(OUT/'checks/independent-smoke.json')
    assert all([data['passed'],human['verified'],step['passed'],restored['passed'],independent['verified']])
    assert load(OUT/'logs/verify-smoke-exit.json')['exit']==0
    assert sha(OUT/'src/verify_smoke.py')==independent['code_sha256']
    for p,h in load(OUT/'inputs/execution.json')['sources'].items():pin(Path(p),h)
    manifest=load(OUT/'inputs/sources.json')
    prior=manifest['prior_gpu_hours']
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    assert len(leases)==2 and all(r['returncode']==0 for r in leases)
    assert {r['action'] for r in leases}=={'step','restore'}
    for l in leases:pin(Path(l['log']),l['log_sha256'])
    hours=sum(r['hours'] for r in leases)
    cfg=load(B/'config.json')
    original=load(B/'audit.json')
    summary=dict(outcome='PREFLIGHT_PASSED',awaiting_owner_acceptance_before_formal_fit=True,
        source=dict(dataset='nvidia/HelpSteer2',attribution=original['attribution'],card=original['card'],
          preference_sha256=original['preference_file_sha256'],ratings_sha256=manifest['pins'][str(B/'sources/train.jsonl.gz')],
          five_human_attribute_fields=data['dimensions'],supervised_attribute_lines=data['supervised_attribute_lines'],
          complexity_supervised=False,last_line='signed direct human preference; independent raw vote compatibility checked',
          audit_reference='checks/data-independent.json',reference_schedule='all 1277 historical L step receipts',model=manifest['base']),
        data=dict(pairs=human['pairs'],unique_side_joins=human['exact_side_keys'],missing_or_ambiguous_joins=0,
          directions=human['directions'],mirror_checks=human['mirrors'],score_support='integer 0..4',
          direct_vote_checks=human['direct_vote_checks'],all_four_attribute_ties=human['all_four_attribute_ties'],
          target_lengths_including_EOS=human['target_lengths'],min_target=20,max_target=24,
          judge_max_sequence=data['max_sequence'],L_weights=data['L_weights'],counts_by_band=data['counts_by_band'],
          natural_cache=data['natural_replays'],reuse_positions=data['cycle_wraps'],excluded=load(OUT/'inputs/replay.json')['excluded']),
        implementation=dict(adapter=cfg['shared_adapter'],optimizer=cfg['training_proposal'],trainable_parameters=step['parameters'],
          teacher='same frozen B0 with adapter disabled and no gradient',KL_definition=manifest['numerical_policy']['kl'],
          judge_weight=0.8,replay_weight=0.2,numerical_limits='inputs/numerics.json',
          raw_tensor_directory='raw/',denominator='mean over assistant positions including EOS, then weighted views',
          detached_teacher=True,teacher_logits_identical_after_update=True,checked_frozen_base_parameters=step['base_versions_unchanged']),
        gpu_smoke=dict(initial_replay=step['initial_replay'],initial_max_logit_delta=step['initial_max_abs_logits'],
          native_replay_targets=step['replay_target_tokens'],vocabulary=step['replay_vocab'],
          KL_direction_control=step['unit'],loss=step['total_loss'],initial_clip_norm=step['preclip_grad']['norm'],
          post_KL=step['post_KL'],post_KL_gradient_norm=step['post_KL_only_gradient']['norm'],
          independent_post_KL=independent['post_step_forward_KL'],independent_CE_objective_delta=independent['delta_from_GPU'],
          largest_actual_shapes=step['stress'],observed_tokenizer_length_warning=2048,model_position_capacity=step['model_position_limit'],
          truncated_examples=0,peak_allocated_GiB=step['peak_GiB'],peak_reserved_GiB=step['reserved_GiB'],
          device_bytes=step['device_bytes'],node=step['node'],gpu_uuid=step['gpu_uuid'],mixed_block_seconds=step['block_wall_s'],
          python=step['python'],torch=step['torch'],cuda=step['cuda'],fresh_process_restore=restored),
        next_action='Controller review. Any authorized formal fit starts from original B0 and seeded initial adapter.',
        counters=dict(api_calls=0,api_USD=0,teacher_samples_generated=0,public_or_TSR_measurements=0,
          formal_steps_this_stage=0,new_formal_fits=0,cumulative_formal_fits=6,disposable_optimizer_steps=1,
          prior_gpu_hours=prior,preflight_gpu_hours=hours,cumulative_gpu_hours=prior+hours,limit_gpu_hours=40),
        scope='Engineering preflight on the training schedule and cached natural replay. No judgment or retention quality measurements.',
        independent_implementation='src/verify_data.py and src/verify_smoke.py; separate implementations, same engineering role')
    index={}
    for name in ('src','inputs','checks','logs','smoke','raw','leases','verification'):
        for p in sorted((OUT/name).rglob('*')):
            if p.is_file():index[str(p.relative_to(OUT))]=dict(bytes=p.stat().st_size,sha256=sha(p))
    dump(OUT/'evidence-index.json',index)
    summary['evidence_index_sha256']=sha(OUT/'evidence-index.json')
    dump(OUT/'summary.json',summary)
    dump(OUT/'status.json',dict(outcome=summary['outcome'],passed=True,formal_fit_started=False,
        awaiting='controller preflight acceptance',open_engineering_gaps=[],summary_sha256=sha(OUT/'summary.json'),
        evidence_index_sha256=summary['evidence_index_sha256'],api_USD=0))
    progress('preflight_complete_awaiting_controller_acceptance',outcome=summary['outcome'],cumulative_gpu_hours=prior+hours)
if __name__=='__main__':main()
