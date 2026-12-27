"""Close the context stress receipt. A completed measurement is distinct from permission to fit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,load,sha,pin,dump,progress
def main():
    prev=OUT.parent/'preflight'
    pool=load(OUT/'checks/pool.json')
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    assert all('returncode' in r for r in leases)
    config=load(OUT/'inputs/config.json'); st=OUT/'checks/smoke-step.json'; rec=OUT/'checks/restore-trace.json'; vr=OUT/'checks/independent.json'
    executed=all(f.exists() for f in (st,rec,vr))
    failed_snapshot=list((OUT/'checks').glob('failure-*.json'))
    if not executed:
        assert failed_snapshot or any(r['returncode'] for r in leases) or (OUT/'logs/no-idle-GPU.json').exists()
    sampled=[r['min_device_free_MiB']*2**20 for r in leases if r.get('min_device_free_MiB') is not None]
    headroom={};perf={};grad={}
    if executed:
        s=load(st);r=load(rec);v=load(vr)
        assert s['passed'] and r['passed'] and v['passed']
        points=[*s['initial'],*s['post'],*s['mixed'],s['replay_memory'],s['update_memory'],s['checkpoint_memory'],*r['reads'],r]
        total=min(q['device_total_bytes'] for q in points)
        reserved=max(q['reserved_peak_bytes'] for q in points)
        allocated=max(q['allocated_peak_bytes'] for q in points)
        observed=min([q['device_free_bytes'] for q in points]+sampled)
        minimum=config['memory_min_free_bytes']
        headroom=dict(total_GiB=total/2**30,allocated_peak_GiB=allocated/2**30,reserved_peak_GiB=reserved/2**30,
            peak_reserved_headroom_GiB=(total-reserved)/2**30,min_device_free_observed_GiB=observed/2**30,
            guard_GiB=minimum/2**30,guard_source='engineering headroom for runtime variability, stated before GPU stress',
            safe=total-reserved>=minimum and observed>=minimum,optimizer_and_checkpoint_included=True,telemetry_samples=sum(r['free_memory_samples'] for r in leases))
        perf=dict(long_F_B_input_tokens_per_second={stage:[round(q['forward_backward_input_tokens_per_second'],2) for q in readings] for stage,readings in [('initial_AB_BA',s['initial']),('post_AdamW_AB_BA',s['post']),('restore_AB_BA',r['reads'])]},
            mixed_input_tokens=s['mixed_input_tokens'],mixed_compute_seconds=s['mixed_compute_seconds'],
            mixed_input_tokens_per_second=s['mixed_input_tokens_per_compute_second'],mixed_wall_seconds_with_evidence_io=s['mixed_wall_including_evidence_io'],
            checkpoint_seconds=s['checkpoint_seconds'],measurement='input_ids actually presented (full native sequence minus final EOS), synchronized CE/KL forward+backward and step, no checkpoint or evidence I/O in compute rate')
        grad=dict(cpu_independent=v,base_frozen=s['base_frozen_verified_tensors'],adapter_trainable=s['trainable_parameter_count'],checkpoint_restored_bitwise=True)
    checks=load(OUT/'checks/backward-comparison.json')
    restore=load(rec)
    repeat_by_order={}
    for order,row in checks['details'].items():
        repeat=row['restore0_vs_restore1']['relative_L2']
        cross=max(row['original_vs_restore0']['relative_L2'],row['original_vs_restore1']['relative_L2'])
        repeat_by_order[order]=dict(max_original_vs_restore_relative_L2=cross,same_state_repeat_relative_L2=repeat)
    state_fields=('adapter_exact','optimizer_exact','cpu_cuda_rng_exact','cursor_exact','replay_logits_bitwise_equal')
    checkpoint_ok=all(restore[k] for k in state_fields) and checks['original_full_native_logits_and_loss_gradients_bitwise_AB_BA']
    # Protocol asks for finite gradients and faithful restoration of state. Compare native backward
    # repeatability separately; the decision does not require bitwise identical parameter gradients.
    safe=executed and headroom['safe'] and pool['passed'] and checkpoint_ok and all(x['all_finite'] for x in v['long_results'])
    grad.update(restore_state_and_native_logits_exact=checkpoint_ok,
        lora_parameter_gradients_bitwise_exact=checks['original_full_parameter_gradients_bitwise_AB_BA'],
        relative_L2_variation=repeat_by_order,
        extra_strict_witness='Exact full-parameter gradient comparison failed; with the same checkpoint, cursor, RNG and inputs, even two backward passes in one process vary.',
        protocol_scope='finite loss and gradients; exact model/optimizer/RNG/cursor restoration and exact native replay; parameter-gradient bitwise equality is an additional diagnostic',
        restored_vs_original_within_observed_same_process_relative_L2_both_orders=all(v['max_original_vs_restore_relative_L2']<=v['same_state_repeat_relative_L2'] for v in repeat_by_order.values()),
        trajectory_bitwise_reproducibility_established=False)
    assert load(OUT/'checks/base-and-path-identity.json')['passed'] and load(OUT/'checks/teacher-identity.json')['passed']
    extra=sum(r['hours'] for r in leases)
    prior=load(prev/'summary.json')['cumulative_gpu_hours']
    assert prior+extra<=40
    status='passed_with_native_backward_variability_pending_owner_acceptance' if safe else ('failed_memory_margin' if executed else 'stress_not_completed')
    files={str(p.relative_to(OUT)):sha(p) for directory in ('src','raw','checks','leases','logs','inputs','smoke') for p in sorted((OUT/directory).rglob('*')) if p.is_file()}
    for path,h in load(OUT/'inputs/execution.json')['sources'].items():pin(path,h)
    dump(OUT/'evidence-index.json',dict(sha256=files))
    state=dict(status=status,context_stress_passed=safe,eligible_for_owner_acceptance=safe,formal_fit_authorized=False,formal_steps=0,
               formal_fit_started=False,disposable_updates=int((OUT/'smoke/update-applied.json').exists()),external_api_calls=0,external_api_cost_usd=0)
    dump(OUT/'summary.json',dict(**state,pool=pool,memory=headroom,throughput=perf,gradient_and_restore=grad,
        config= 'inputs/config.json',adapter_checkpoint_scope='temporary stress-only, never formal initialization',
        allocated_gpu_hours=extra,cumulative_gpu_hours=prior+extra,gpu_uuids=[r['gpu_uuid'] for r in leases],
        strict_witness_failure_receipts=[load(p) for p in failed_snapshot],interrupted_gpu_attempts=[dict(action=r['action'],uuid=r['gpu_uuid'],exit=r['returncode'],error=r.get('error'),log=r['log']) for r in leases if r['returncode']!=0],evidence_index_sha256=sha(OUT/'evidence-index.json')))
    dump(OUT/'status.json',dict(**state,summary_sha256=sha(OUT/'summary.json')))
    progress('completed_context_stress',measurement_status=status)
if __name__=='__main__':main()
