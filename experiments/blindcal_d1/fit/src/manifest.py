"""CPU readiness only, never an authorization to use the D1 lease for a Fit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from fractions import Fraction
from collections import Counter
import fit_plan
ROOT_HASH='07d6a3aaf9d107625bc026c977c90102746a6e02076ebc4cebe5d81a6c0842a3'
def digest(q):
    return {p.name:hashfile(p)for p in q}
def originals():
    assert hashfile(SPEC)==ROOT_HASH
    hidden_cpu()
    assert all(os.environ[k]=='1'for k in ('OMP_NUM_THREADS','TORCH_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','OPENBLAS_NUM_THREADS'))
    assert not os.environ['CUDA_VISIBLE_DEVICES']and os.environ['NVIDIA_VISIBLE_DEVICES']=='none'
    p=read(D/'protocol.json')
    for src,folder in [('fit',HERE_F),('d1',HERE)]:
        for f in folder.glob('*.py'):compile(f.read_bytes(),str(f),'exec')
    return dict(D1=pin(),D0_excluded=hashfile(D0/'PERMANENT_EXCLUSIONS.json'),
        D1_excluded=hashfile(D/'PERMANENT_EXCLUSIONS.json'),interface=hashfile(HERE/'prompts.json'),
        user_spec=ROOT_HASH,objective=hashfile(HERE/'joint.py'),fit_prep_grammar=hashfile(HERE_F/'verify_work.py'),
        backbone_ledger=hashfile(D/'checks/assets.json'),closure=idh(p['runtime']))
def validate():
    refs=originals()
    j={p.stem:read(p)for p in CHECK.glob('*.json')}
    for grp,row,name in [('people','implementation','fit_people'),('recount','proof_script','recount'),
         ('screen','implementation','human_source'),('screen','extra_safety','safety'),
         ('hs2-recheck','implementation','hs2_recheck'),('dedup','implementation','dedup'),
         ('proof-grammar','implementation','check_truth'),('proof-grammar','rule','verify_work'),
         ('near-design','script','neighbors'),('schedule','test','check_streams'),('schedule','version','fit_plan'),
         ('panels','verification','check_panels'),('panels','rule_hash','panel_math')]:
        assert hashfile(HERE_F/(name+'.py'))==j[grp][row],(grp,row,name)
    for grp,sub in [('gradient','hashes'),('assembly-final','versions'),('training-receipts','hashes'),('episode','hashes'),('archive','code')]:
        for name,dig in j[grp][sub].items():
            assert hashfile(next(p/name for p in [HERE_F,HERE]if (p/name).is_file()))==dig,(grp,name)
    for grp,sub,name in [('people','audit_sha256','final-screen'),('proof-grammar','exact_prefix_tokens','claim-teachers'),
        ('near-design','blinded_input','near-inputs'),('near-design','join_key','near-index'),('schedule','monitor','monitor'),
        ('schedule','static_plan','static-steps'),('recount','paired_variants','program'),('people','sha256','people'),
        ('expansion','review_expanded','review-expanded')]:
        assert hashfile(HROOT/(name+'.json'))==j[grp][sub],(grp,name)
    for f,dg in j['panels']['source_hashes'].items():
        assert f.endswith('.py')and hashfile(E/f)==dg
    assert hashfile(PC/'src/runtime.py')==j['assembly-final']['historical_parser']
    assert hashfile(HS3/'src/near.cpp')==j['near-build']['source']
    h,p,a=fit_plan.population()
    r=j['recount'];scr=j['screen'];near=j['near-design']
    assert r['ok'] and scr['training_only'] and scr['direct_labels'] and not scr['load_eval']
    assert r['hs2_exact_plus_winner']==1152 and r['hs3_exact_plus_winner']==384
    assert r['duplicate_components']==r['overlaps']==r['near_between_pairs']==0
    assert idh(h)==j['people']['training_sha']and idh(p)==j['program']['views_digest']
    assert len(p)==576 and len(h)==1536 and len(a)==24
    assert r['maximum_input_plus_224']<=4096
    for i,yr in j['people']['length_quotas_per_side'].items():
        for b,n in enumerate(yr):
            assert Counter(longwin(z) for z in h.values()if z['corpus']==i and band(z)==b)=={'short':n,'long':n}
    prog=j['program'];assert len(prog['cells'])==48 and set(prog['cells'].values())=={6}
    assert all(v==.5 for v in prog['balanced_accuracy_by_construction'].values())
    pairs=Counter((v['family'],v['style'])for v in p.values())
    assert len(pairs)==48 and set(pairs.values())=={12}
    assert all(len(x['candidates'])==2 for d in (p,h) for x in d.values())
    assert near['generated']==0 and (near['root_n'],near['K'],near['temperature'])==(288,4,1.)
    proof=j['proof-grammar']
    assert proof['canonical']==proof['equivalent']==576 and proof['rejected']==5136
    assert proof['candidate_inputs_to_step1']==0 and proof['teacher_directions']==1152
    assert proof['test_trajectories_used_for_training']==0
    sched=j['schedule'];tests=sched['fixtures']
    assert len(tests)==9 and all(t['steps']==384 and t['all_views_once']and not t['drop_failed_predictions']for t in tests)
    for t in tests:
        assert all(Fraction(t['shares'][k])==Fraction(n,100) for k,n in zip(fit_plan.STREAMS,(42,18,10,10,4,6,10),strict=True))
    assert {x['events']['claim']for x in tests}=={612,615,648}
    assert sched['monitors_outside_first_64_and_anchors']
    w=j['gradient'];e=j['assembly-final']
    assert w['static_only'] and not w['cuda'] and not w['pretrained_model_loaded']
    assert w['tiny_before']['oracle_kl']==[0,0,0]and min(w['tiny_after_synthetic_perturbation']['oracle_kl'])>0
    err=max(w[k]['parallel_vs_full_grad_max'] for k in ('tiny_before','tiny_after_synthetic_perturbation'))
    assert err<3e-6 and w['optimizer']=='torch.optim.AdamW(fused=True)' and w['blocked_cpu_adam'] and w['blocked_unleased_entry']
    assert e['seeded_inverse_cdf_checks']==192 and e['prefix_checks']==30 and e['forced_bad_first_work']==e['retained_bad_first_program']==288
    assert e['full_program']==576 and e['fixture_only']and e['human_bt']==1536 and not e['fit_lease_allowed']
    assert w['fit_steps']==e['optimizer_steps']==e['generated_sequences']==sched['formal_steps_executed']==0
    gates=j['panels']
    assert gates['tests']==3060 and not gates['actual_panel_reads']
    assert j['archive']['synthetic_inputs'] and j['archive']['negative_controls']==7
    flow=j['episode']['measurements']
    assert flow['question_only']==675 and flow['both_orders_including_brief']==2552 and flow['monitor_32_plus_32']
    assert len(j['training-receipts']['negative_rejections'])==13 and not j['training-receipts']['train_updates']
    assert not any(j[g]['real_panel_reads'if g=='archive'else 'archive_reads']for g in ('archive','episode'))
    code=digest(sorted(p for p in HERE_F.iterdir()if p.suffix in ('.sh','.py')))
    private=digest(sorted(HROOT/p for p in ('people.json','program.json','final-screen.json','near-inputs.json','near-index.json',
        'monitor.json','claim-teachers.json','static-steps.json','safety-quarantine.json')))
    checks=digest(sorted(f for f in CHECK.glob('*.json')if f.name!='assembly.json'))
    gatespec=dict(instrument_T3='native T1 six-digit mass min .50 and mean .90 separately',
        counts=dict(closed=[730,768],public=[518,544],anchor=[8,8],pool=[599,630],diverse=[367,386]),
        closed=dict(source_both=[168,192],dual=[84,96],discrete=[84,96],natural=[42,48],reference=100,
                    min_net=22,mcnemar_one_sided_max=.05),
        public=dict(complete=[259,272],anchors=[8,8],short=[61,107],near=[47,69],long=[141,165],
                    opposite_max=54,strictly_greater_than_05_quantiles=[0.,-.08,-.03],
                    controls=['raw_D','Cal_D','paired_raw'],bootstrap_n=10000,bootstrap_seed=20261130),
        same_temperature=dict(constrained_dual_gap_ge_030=[6,10],strict_reversal_le=[157,315],wide=[63,315],wide_reversal_max=.2),
        diverse_main=dict(strict_same=[116,193],wide=[78,193],wide_reversal_max=.2,consensus=[29,39],
              additional_brief_reporting_only=108,different_source_reporting_only=169),
        endpoint=dict(n_human=32,n_program=32,max_lost=4,net_gain_min=0,strict_same_gain_min=3,both_right_gain_min=0,
             both_wrong_growth_max=2,compatible_loss_max=3,source='paired_monitor.py and signed PairCal endpoint'),
        action='all required, no score trade. Passing authorizes review only')
    draft=dict(study='BlindCheck-Cal-v2-Fit',state='CPU_PREPARATION_ONLY',
        launch_allowed=False,lease=None,upstream=refs,check_digests=checks,code=code,train_pins=private,
        authorization='D1 A and B both pass, independent replay, hardware return, newly confirmed full pair.py boundary only; never reuse D1',
        source='Qwen/Qwen2.5-14B-Instruct raw BF16, offline, fresh seed 20261130. Never D1 adapter.',
        hardware=dict(threads=1,loader_workers=0,inputs='staged CUDA tensors',state='FP32 CUDA only, 100664064 bytes including counters',
             fused=True,offload=False,replicas=2,reduce='NCCL SUM',never_use_utilization_for_admission=True),
        human=dict(corpus=j['people']['corpus'],length_bins_right_closed=[50,150,400,900,None],
             counts_per_winning_length=j['people']['length_quotas_per_side'],
             ticket='direct preferences only; signed original winners; blind natural Focus + <=3 natural lines',
             scope=j['people']['safety'],kl_boundary='longest full token wholly before Score A. No score or EOS in comparison KL'),
        program=dict(training_families=list(OLD+PROXY),styles=list(STYLES),n_sources_per_cell=6,views=576,
             q_cap=256,terminal_note_cap=128,b_cap=224,implementation='D1 exact physical interface',
             verified_CE='native complete Work+Reference+EOS accepted by verify_work only; unverified work is never a target',
             claim_and_rank='all 576 plus retained real nearest pairs, both orders. Two lines before Score A. Score B preceded by unadapted model argmax among 6 digits conditioned on exact claims. Never force the winner digit.'),
        hard_neighbors=dict(N=288,K=4,T=1,limit=24,slots='one hash-selected variant per root, max one pair per root',
            pass_supply='36..72, all 3 classes, answer only, matched carrier, length ratio >=.8 on characters and tokens',
            instruction=near['instruction'],no_refill=True),
        optimization=dict(steps=384,formal_runs=1,only_endpoint=True,rank=16,alpha=32,target=['q_proj','v_proj'],
             lr=5e-5,betas=[.9,.999],epsilon=1e-8,clip=1.,weight_decay=.01,trainable=12582912,optimizer=w['optimizer'],
             mass_percent=dict(zip(fit_plan.STREAMS,(42,18,10,10,4,6,10))),
             normalization='mean human pairs, CE mean over target tokens per tape then order, within program root mean over eligible views then equal root weight, per-stream integral over 384 steps',
             ranking='mean orders of softplus(-m)+0.05m, plus rho(a+b)/64. Program only +0.10 mean relu(0.30-m)^2',
             rho='x^2 through abs(x)=2, 4abs(x)-4 thereafter',digit_temperature=3,
             kl='raw teacher, same whole-sequence inputs, T1 forward KL p_base||p_adapter all vocabulary. 384 Focus + comparison anchors, 24 dialogue anchors cycling 16 times.'),
        required_before_fit=['raw training-only supply verified','actual activation and numerical/checkpoint witnesses',
          'signed and replayed gradient and memory tests under CUDA','unchanged exposure, eligibility and gate receipts'],
        panels=gatespec,restrictions=['no protected data in CPU package','HS2/3 direct human vote training only',
        'no external API','no TSR','no HH','no change to old controls','no test access before final checkpoint'])
    receipt=dict(status='CPU_PREPARED_CONDITIONAL',n_scripts=len(code),evidence_files=len(checks),d1=pin(),
        human=j['people']['corpus'],even_by_winner_per_bin=j['people']['length_quotas_per_side'],
        cross_pair_overlap=0,source_count=288,program_views=576,both_orders=1152,
        algebra_checks=[576,576,5136],corrective_hard_failures_retained_in_fixture=288,trial_schedules=len(tests),
        gradient_cpu_fixture_max_error=err,protocol_gates=gates['tests'],directions_in_synthetic_replay=2552,
        replay_includes_reporting_only=216,actual_gpu_samples=0,actual_panel_reads=0,formal_fit_steps=0,active_fit_lease=False,
        conditions_pending=['D1 checks','new full-job boundary agreement','observed T=1 supply and valid natural comparison supply',
                            'CUDA runtime checks, fit and evaluation'])
    return draft,receipt
def run():
    draft,summary=validate()
    create=sys.argv[1:]==['--prepare']
    assert create or len(sys.argv)==1
    p=F/'protocol-draft.json'
    if create:write(p,draft)
    assert read(p)==draft
    summary['protocol_draft']=hashfile(p)
    if create:write(F/'cpu-summary.json',summary)
    assert read(F/'cpu-summary.json')==summary
    print('PASS CPU only',compact(summary))
if __name__=='__main__':run()
