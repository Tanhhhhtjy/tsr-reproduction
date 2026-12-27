from spec import *
from workspace import load,progress
from collections import Counter
def main():
    d=load(OUT/'checks/data.json');leak=load(OUT/'checks/anti-template.json');dc=load(OUT/'checks/decontamination.json');blind=load(OUT/'checks/blind-prep.json')
    smoke=load(OUT/'checks/smoke-step.json');restore=load(OUT/'checks/recovery.json');ind=load(OUT/'checks/independent-smoke.json')
    for split in ('train','holdout'):
        for suffix,h in d['build']['hashes'][split].items():assert filehash(OUT/'raw'/(split+suffix))==h
    for name,h in blind['hashes'].items():assert filehash(OUT/'packets'/(name+'.jsonl'))==h
    sched=load(OUT/'inputs/schedule.json')['blocks'];assert len(sched)==1500 and set(r for b in sched for r in b['rows'])==set(range(6000))
    assert [b['rows'] for b in sched[:2]]==[smoke['block_rows'],[x['row'] for x in load(OUT/'inputs/pairs.json')[4:]]]
    assert all(filehash(p)==h for p,h in load(OUT/'inputs/execution.json')['sources'].items())
    assert smoke['data_gradient_optimizer_steps']==0
    assert int(smoke['initial_replay']['KL'])==0 and smoke['initial_replay']['KL']==0. and ind['initial_three_logits_exact']
    assert max(s.get('shape_length',s.get('length',0)) for s in smoke['stress'])==max(d['build']['longest_context'].values())
    passed=all([d['verified'],d['pairs']==6600,d['mirror_views']==13200,leak['passed'],dc['passed'],blind['passed'],smoke['passed'],restore['passed'],ind['verified']])
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    state='PROGRAMMATIC_PASS_AWAIT_INDEPENDENT_BLIND_REVIEW' if passed else 'PROGRAMMATIC_GATE_FAILED'
    base=15.350810295940093;total=sum(x.get('hours',0) for x in leases)
    result=dict(state=state,programmatic_passed=passed,overall_D0_passed=False,eligible_to_train=False,formal_fits=0,data_gradient_optimizer_steps=0,external_model_calls=0,api_usd=0,
        counts=d['build']['counts'],coverage=d['actual_split_balance'],structures=d['structure_counts'],errors=d['errors'],views=d['mirror_views'],
        budgets=dict(max_target_with_eos=d['build']['max_target_including_eos'],longest=d['build']['longest_context']),frozen_raw=d['build']['hashes'],oracle_evaluations=d['truth_and_counterfactual_evaluations'],
        decontamination={k:{j:v[j] for j in ('exact','near','distinct_views')} for k,v in dc['scope'].items()},candidate_overlap=dc['cross_split_candidate_text_exact'],
        anti_template={k:{j:v[j] for j in ('n','classifier','max_single_deviation')} for k,v in leak['metrics'].items()},
        blind=dict(packet_hashes=blind['hashes'],pairs=60,per_family=blind['per_family'],human_results=None,required='0 critical counterexamples and >=57/60 consensus with program after independent review and blind adjudication'),
        gpu=dict(uuid=smoke['gpu_uuid'],model='A800',full_vocab=ind['vocabulary_size'],KL_initial=ind['initial_KL'],KL_sentinel=ind['post_step_forward_KL'],
           peak_allocated_GiB=smoke['peak_GiB'],peak_reserved_GiB=smoke['reserved_GiB'],restored_full_logits_exact=restore['full_replay_logits_bitwise_equal'],
           disposable_data_independent_sentinel_steps=1,new_card_hours=total,cumulative_card_hours=base+total),schedule_blocks=len(sched),protocol_sha256=load(OUT/'checks/source-integrity.json')['protocol'])
    write('summary.json',result)
    files=[p for folder in ('src','raw','checks','inputs','logs','smoke','packets','leases','withheld') for p in (OUT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    write('evidence-index.json',dict(sha256={str(p.relative_to(OUT)):filehash(p) for p in sorted(files) if 'packet-key'!=p.name},summary_sha256=filehash(OUT/'summary.json')))
    write('status.json',dict(state=state,programmatic_passed=passed,overall_D0_passed=False,eligible_to_train=False,pending=['two independent blind votes','coordinator adjudication and acceptance'],summary_sha256=filehash(OUT/'summary.json'),evidence_index_sha256=filehash(OUT/'evidence-index.json')))
    progress(state,programmatic_passed=passed,eligible_to_train=False,human_votes_received=0,next_action='coordinator dispatches anonymized packets')
if __name__=='__main__':main()
