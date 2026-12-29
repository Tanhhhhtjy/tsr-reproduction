"""CPU-only freeze in two passes. Bind both protocols before requesting any lease."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import jobs,cache3,fit_plan,strata
AUTH='e0e735c8921f0274387fa288d1fa671d22f31e0e7f5970cd5bf1ab45d6a2b629'
def files(root,paths):return {str(f.relative_to(root)):hashfile(f)for f in sorted(paths)}
def static():
    hidden_cpu()
    assert hashfile(SPEC)==AUTH
    assert read(CHECK/'contract.json')['cpu_only']
    assert read(CHECK/'dry-layout.json')['blind_only']==2112
    for phase in ('d4','cache','train','measure'):
        rec=read((D/'checks'if phase=='d4'else CHECK)/f'dry-{phase}.json')
        assert rec['exit_codes']==[0,0]and rec['landlock'] and not rec['cuda']
    assert read(D/'checks/people.json')['exclusion']==hashfile(D/'PERMANENT_EXCLUSIONS.json')
    assert read(D/'checks/first.json')['manifest']==hashfile(D/'inputs/blind/manifest.json')
    assert len(jobs.load_inputs(Q))==256
    assert layout.PROMPTS['Q']==SPEC.read_text().split(chr(96)*3+'text\n')[1].split('\n'+chr(96)*3)[0]
    assert hashfile(HERE/'native.py')==hashfile(D.parent/'d2/src/native.py')
    assert hashfile(HROOT/'near-kept.json')=='07f4f41c7a328362d9d7334ee5b89dfc9b9f7c19b16222e80edda80374b69ffa'
    assert len(read(HROOT/'reused-extractions.json'))==106
    quota=strata.validate(fit_plan.population()[0])
    assert len(quota)==20 and sum(quota.values())==1536
    assert hashfile(F/'protocol-draft.json')==OLD_PIN
    return dict(spec=AUTH,runtime_sha=idh(fit_code()),d4_runtime_sha=idh(digest_code()),test_sha=hashfile(CHECK/'contract.json'),ready=True,devices=[])
def base_contract():
    return dict(spec=AUTH,model='Qwen/Qwen2.5-14B-Instruct',origin='base only, fresh zero increment, r16 alpha32 q/v, seed 20261130',
        decode='greedy, EOS or cap; full BF16 vocabulary ledger; paired T=3 expectation; only terminal Reference value forwarded; C candidate-only',
        caps=layout.LIMITS,prompts={k:th(v)for k,v in layout.PROMPTS.items()},
        objective=dict(human=.42,program=.18,q_obj_kl=.06,C=.08,verdict=.02,focus_kl=.04,compare_kl=.10,dialogue_kl=.10,
            soft=.05,program_margin=.30,margin_weight=.10,huber_delta=2,rho_normalizer=48,q_ce=False),
        optimizer=dict(name='fused AdamW',lr=5e-5,weight_decay=.01,clip=1.,all_inputs_and_state='CUDA',offload=False),
        uuid=UIDS,lease=dict(seconds_max=2100,active_donor=['wave6_ungated','wave5_full_meta'],exclude_wave_transition=True,exclude_wave7=True,
            boundary='whole pair tree exited + successful receipt + no foreign + idle both <100MiB + no successor selection, or authorized donor READY/GO',
            handback='both, MemAvailable >=220GiB and donor re-occupancy required',observe_seconds=300,d4_max=1,fit_v4r_max=5,absolute_max=6),
        protected=['HH375','TSR','new baseline','external APIs','remote push','main'],state='frozen')
def first():
    s=static()
    material=[D/'PERMANENT_EXCLUSIONS.json',D/'inputs/blind/manifest.json']
    material+=[D/'checks'/(x+'.json') for x in ['dry-d4','assets','people','program','first']]
    material+=[PRIV/(x+'.json')for x in ['witness-program','witness-human','discard-program','discard-human','dialogue-rows','general']]
    p={**base_contract(),'stage':'D4','inputs':files(D,material),'runtime':digest_code(),'input_key':input_pin(),
       'independent_reader':files(V4,[HERE_F/(n+'.py')for n in ['fit_common','audit_sampling','audit_io']]),
       'D4_data':dict(seed=SEED,prior_registry_hash=hashfile(D.parent/'d3/PERMANENT_EXCLUSIONS.json'),human_reuse='D3 identical safety-cleared non-fit partition',dev_sources=48,dev_views=96,families=['courier','studio','unless_mutex','quorum4','odd3','net_packs'],styles=STYLES,
          mixed=16,micro_sources=48,micro_views=96,micro_human=48,dialogue=24,permanently_excluded=True,disposable_steps=48),
       'gates':dict(G1=dict(min_double=40,min_correct=86,max_cap=1,min_mixed_focus=14,mixed_n=16),G2=dict(min_double=40,max_drop=1,min_dual_both_claims=22,min_end_double=39),
           G3=dict(max_intrusion_pre=1,max_intrusion_post=1,min_native=44,initial_KLs=[0]*4,finite=True)),
       'exit':'At first failure STOP_D4, no formal fit. All passed and release verified: FIT_AFTER_CONFIRMED_HANDOFF.'}
    write(D/'protocol.json',p)
    write(D/'freeze.json',dict(protocol=pin(),spec=AUTH,utc=read(D/'freeze.json')['utc']if(D/'freeze.json').exists()else utc(),static=s))
    verify_pin();jobs.authorize(Q)
    print('D4',pin(),flush=True)
def final():
    s=static()
    verify_pin()
    if not(CHECK/'initial.json').exists():cache3.start()
    assert read(CHECK/'initial.json')==read(CHECK/'dry-layout.json')
    assert len(cache3.inputs(Q))==2112
    material=list(CHECK.glob('*.json'))+list(HROOT.glob('*.json'))+[RUN/'inputs/blind/manifest.json']
    data=files(V4,material)
    assert not (RUN/'cursor.json').exists()
    payload={**base_contract(),'d4':pin(),'runtime':fit_code(),'inputs':data,'stage':'v4r','require':'FIT_AFTER_CONFIRMED_HANDOFF',
        'quota':strata.N,'eligibility':'1690 accepted, 89 permanent exclusions, exact quotas from remaining 1601, 65 unused HS2 reserves, exact-match bucket reuse after exhaustion',
        'admission':dict(min_native=1383,n=1536,eligible_focus_min=1152,selected_focus=384,program_min=461,min_each_family=24,program_views=576,n_family=12,
              reused_neighbors=26,previous_extractions=106),
        'schedule':dict(steps=384,formal_fits=1,human=['HS2','HS2','HS2','HS3'],joint_twins=True,at_most_one_root=True,
             normalization='per participating source then per eligible variant; require exact integral shares',resumption='GPU parameters and full Adam state only'),
        'measurement':dict(steps=[384],seal=['739 blind notes','unique reference branch candidate C','2680 directions','BF16 independent replay','label join'],
                original_panels=[192,272,15,24],anchors=4,monitor=64,previous_thresholds='unchanged v3r, PairCal',
                same='before<50: delta>=3; otherwise after>=52 AND delta>=0',other_checks=['loss<=4','gain>=loss','both_correct_delta>=0','both_wrong_delta<=2','program_compatible_delta>=-3']),
        'release':'No further steps after acceptance or any scientific stop.'}
    write(V4/'protocol.json',payload)
    write(V4/'freeze.json',dict(protocol=hashfile(V4/'protocol.json'),spec=AUTH,d4=pin(),utc=read(V4/'freeze.json')['utc'] if(V4/'freeze.json').exists()else utc(),static=s))
    print('Fit v4r',hashfile(V4/'protocol.json'))
if __name__=='__main__':
    arg=sys.argv[1];{'check':lambda:print(static()),'first':first,'final':final}[arg]()
