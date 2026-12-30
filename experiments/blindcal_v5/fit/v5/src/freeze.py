"""CPU-only freeze in two passes. Bind both protocols before requesting any lease."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import jobs,cache3,fit_plan,strata
AUTH='db45e593258271ff1c19795e847eec1a0053ef6a54f04789bb5413673811d366'
def files(root,paths):return {str(f.relative_to(root)):hashfile(f)for f in sorted(paths)}
def static():
    hidden_cpu()
    assert hashfile(SPEC)==AUTH
    assert read(CHECK/'contract.json')['cpu_only']
    assert read(CHECK/'dry-layout.json')['blind_only']==2160
    for phase in ('d5','cache','train','measure'):
        rec=read((D/'checks'if phase=='d5'else CHECK)/f'dry-{phase}.json')
        assert rec['exit_codes']==[0,0]and rec['landlock'] and not rec['cuda']
    assert read(D/'checks/people.json')['exclusion']==hashfile(D/'PERMANENT_EXCLUSIONS.json')
    assert read(D/'checks/first.json')['manifest']==hashfile(D/'inputs/blind/manifest.json')
    assert len(jobs.load_inputs(Q))==256
    import textwrap
    texts=SPEC.read_text().split(chr(96)*3+'text\n')[1:]
    assert len(texts)==3 and all(layout.PROMPTS[k]==textwrap.dedent(t.split(chr(96)*3)[0]).strip() for k,t in zip(['B_open','Q','B_obj'],texts))
    assert read(CHECK/'v5.json')['numeric']['synthetic_initial_kl']==[0.,0.,0.,0.]
    assert read(D/'checks/socket-fixture.json')['physical_gpu_calls']==0
    assert read(D/'checks/ledger-fixture.json')['independent_rows']==4
    assert read(CHECK/'program-extended.json')['full']==hashfile(HROOT/'program.json')
    assert hashfile(V5/'analysis/gatecard.py')==read(CHECK/'thresholds.json')['code']
    assert read(CHECK/'thresholds.json')['gates']==44
    assert hashfile(HERE/'native.py')==hashfile(D.parent/'d2/src/native.py')
    assert hashfile(HROOT/'near-kept.json')=='07f4f41c7a328362d9d7334ee5b89dfc9b9f7c19b16222e80edda80374b69ffa'
    assert len(read(HROOT/'reused-extractions.json'))==106
    quota=strata.validate(fit_plan.population()[0])
    assert len(quota)==20 and sum(quota.values())==1536
    assert hashfile(F/'protocol-draft.json')==OLD_PIN
    return dict(spec=AUTH,runtime_sha=idh(fit_code()),d5_runtime_sha=idh(digest_code()),test_sha=hashfile(CHECK/'contract.json'),ready=True,devices=[])
def base_contract():
    return dict(spec=AUTH,model='Qwen/Qwen2.5-14B-Instruct',origin='base only, fresh zero increment, r16 alpha32 q/v, seed 20261130',
        decode='greedy, EOS or cap; full BF16 vocabulary ledger; paired T=3 expectation; only terminal Reference value forwarded; C candidate-only',
        router=dict(Q='question only',Reference='isolated C then B_obj with authoritative top slots, symmetry preserved',
           Focus_or_none='B_open check=[] 128 zero mask positions, never inject a note',monitor='normal routes in both directions before and after Fit'),
        caps=layout.LIMITS,prompts={k:th(v)for k,v in layout.PROMPTS.items()},
        objective=dict(human=.44,program=.16,q_obj_kl=.06,C=.07,verdict=.03,focus_kl=.04,compare_kl=.10,dialogue_kl=.10,
            soft=0.,bt='softplus(-margin)',program_margin=.30,margin_weight=.10,huber_delta=2,rho_normalizer=64,q_ce=False,compare_KL='suffix[:coords[0]] including Score A: marker, excluding score digits',max_comparison_lines=4),
        optimizer=dict(name='fused AdamW',lr=5e-5,weight_decay=.01,clip=1.,all_inputs_and_state='CUDA',offload=False),
        uuid=UIDS,lease=dict(seconds_max=2100,active_donor=['watchdog_hold_0_1.py:2138612','plasticity-wave8','explicitly authorized plasticity supervisor'],
            boundary='approved tsr-v5-* only, pinned peer UID/PID/birth, READY/GO before dual UUID vacancy twice <100MiB, keep until both exit and vacancy; reconnect only before any GO byte',
            handback='both, MemAvailable >=220GiB and donor re-occupancy required',observe_seconds=300,d5_max=1,fit_v5_max=5,absolute_max=6),
        protected=['HH375','TSR','new baseline','external APIs','remote push','main'],state='frozen')
def first():
    s=static()
    material=[D/'PERMANENT_EXCLUSIONS.json',D/'inputs/blind/manifest.json']
    material+=[D/'checks'/(x+'.json') for x in ['dry-d5','assets','people','program','first','immutable-history','legacy-supply','socket-fixture','ledger-fixture']]
    material+=[PRIV/(x+'.json')for x in ['witness-program','witness-human','discard-program','discard-human','dialogue-rows','general']]
    p={**base_contract(),'stage':'D5','inputs':files(D,material),'runtime':digest_code(),'input_key':input_pin(),
       'independent_reader':files(V5,[HERE_F/(n+'.py')for n in ['fit_common','audit_sampling','audit_io']]),
       'D5_data':dict(seed=SEED,prior_registry_hash=hashfile(D.parent/'d4/PERMANENT_EXCLUSIONS.json'),human_reuse='D2 exact 16 mixed + 48 micro, D4 unchanged 24 KL dialogues',micro_family_balance='13 families with 3 or 4 fresh roots each; 12 each style',dev_sources=48,dev_views=96,families=['courier','studio','unless_mutex','quorum4','odd3','net_packs'],styles=STYLES,
          mixed=16,micro_sources=48,micro_views=96,micro_human=48,dialogue=24,permanently_excluded=True,disposable_steps=48),
       'gates':dict(G1=dict(min_double=40,min_correct=86,max_cap=1,min_mixed_focus=15,mixed_n=16,min_quorum4_double=7),G2=dict(min_double=40,max_drop=1,min_dual_both_claims=22,min_end_double=40,require_unique_match_both_orders_debiased_accuracy=1.,require_nonempty=True),
           G3=dict(max_intrusion_pre=1,max_intrusion_post=1,initial_KLs=[0]*4,finite=True,
             mixed='B_open objective intrusion on either order, Reference route separately reported',
             paired_open='fixed B_open with empty prior on the 48 HS2 pairs at both endpoints',
             valid_per_endpoint=94,out_of=96,forbid_Response_A_score=True,paired_loss_max=1,
             delta_ratio_min=.75,bias_growth_max=.05,invalid='missing order = incorrect, zero magnitude on a fixed denominator of 48',
             delta='(ab-ba)/2',bias='abs(ab+ba)/2')),
       'exit':'At first failure STOP_D5, no formal fit. All passed and release verified: FIT_AFTER_CONFIRMED_HANDOFF.'}
    write(D/'protocol.json',p)
    write(D/'freeze.json',dict(protocol=pin(),spec=AUTH,utc=read(D/'freeze.json')['utc']if(D/'freeze.json').exists()else utc(),static=s))
    verify_pin();jobs.authorize(Q)
    print('D5',pin(),flush=True)
def final():
    s=static()
    verify_pin()
    if not(CHECK/'initial.json').exists():cache3.start()
    assert read(CHECK/'initial.json')==read(CHECK/'dry-layout.json')
    assert len(cache3.inputs(Q))==2160
    material=list(CHECK.glob('*.json'))+list(HROOT.glob('*.json'))+[RUN/'inputs/blind/manifest.json']
    data=files(V5,material)
    assert not (RUN/'cursor.json').exists()
    payload={**base_contract(),'d5':pin(),'runtime':fit_code(),'inputs':data,'stage':'v5','require':'FIT_AFTER_CONFIRMED_HANDOFF',
        'quota':strata.N,'eligibility':'1690 accepted, 89 permanent exclusions, exact quotas from remaining 1601, 65 unused HS2 reserves, exact-match bucket reuse after exhaustion',
        'admission':dict(min_native=1383,n=1536,eligible_focus_min=1152,selected_focus=384,program_min=500,min_each_family=24,program_views=624,n_family=13,
              reused_neighbors=26,previous_extractions=106),
        'schedule':dict(steps=384,formal_fits=1,human=['HS2','HS2','HS2','HS3'],joint_twins=True,at_most_one_root=True,
             program_roots=312,program_events=650,empty_program_steps=72,quorum_seed='BlindCheck-Cal/Fit/20261230/v5/quorum4',
             preserve_monitor='fixed v4r list, whole-source swap of blocks 63 and 65 to keep all monitor inputs out of the first 64 steps',
             normalization='per participating source then per eligible variant; require exact integral shares',resumption='GPU parameters and full Adam state only'),
        'measurement':dict(steps=[384],seal=['739 blind notes','unique reference branch candidate C','2680 directions','BF16 independent replay','label join'],
                gate_count=44,table_digest=hashfile(CHECK/'thresholds.json'),original_panels=[192,272,15,24],anchors=4,monitor=64,previous_thresholds='unchanged v3r, PairCal',
                same='before<50: delta>=3; otherwise after>=52 AND delta>=0',other_checks=['loss<=4','gain>=loss','both_correct_delta>=0','both_wrong_delta<=2','program_compatible_delta>=-3']),
        'release':'No further steps after acceptance or any scientific stop.'}
    write(V5/'protocol.json',payload)
    write(V5/'freeze.json',dict(protocol=hashfile(V5/'protocol.json'),spec=AUTH,d5=pin(),utc=read(V5/'freeze.json')['utc'] if(V5/'freeze.json').exists()else utc(),static=s))
    print('Fit v5',hashfile(V5/'protocol.json'))
if __name__=='__main__':
    arg=sys.argv[1];{'check':lambda:print(static()),'first':first,'final':final}[arg]()
