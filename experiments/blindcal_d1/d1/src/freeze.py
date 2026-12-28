"""One bounded D1, not an authorization for Fit or a team GPU admission."""
from pathlib import Path
import sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import jobs,guard,handoff
def freeze():
    clear_devices()
    for p in ['freeze.json','launched.json','protocol.json','signals/blind.json','devices/granted.json']:
        ensure(not (D/p).exists(),p)
    spec='07d6a3aaf9d107625bc026c977c90102746a6e02076ebc4cebe5d81a6c0842a3'
    ensure(hashfile(SPEC)==spec)
    keys=['checks/'+s+'.json'for s in ['assets','cpu','chain','cpu-objective','witness-program','discard-program','program-splits','first','people','human-bank','pipes']]
    keys+=['private/'+s+'.json'for s in ['witness-program','witness-human','discard-program','discard-human','general']]
    keys+=['inputs/blind/manifest.json','PERMANENT_EXCLUSIONS.json','private/denied-canary']
    hashes={f:hashfile(D/f)for f in keys}
    raw=read(D/'checks/cpu.json')
    assert raw['passed'] and raw['cpu_only']and raw['d1_generated']==0 and raw['checked_files']==digest_code()
    assert raw['lease']['cases']==2048 and raw['physical']['only_questions']==256
    assert raw['physical']['all_layouts']==NREQ
    assert read(D/'checks/chain.json')['n_steps']==48
    a=read(D/'checks/cpu-objective.json')
    assert a['initial']==[0.,0.,0.] and all(z>0 for z in a['perturbed'])and a['finite_difference_max']<1.e-8 and a['optimizer_steps']==0
    p=read(D/'checks/pipes.json')
    assert p['codes']==[0,0] and p['resident_sha']==hashfile(HERE/'resident.py') and p['handoff_sha']==hashfile(HERE/'handoff.py')
    assert len(p['events'])==8 and all(o['cuda_initialized']is False for o in p['events'])
    assert read(D/'checks/program-splits.json')['d0']==hashfile(D0/'PERMANENT_EXCLUSIONS.json')
    assert read(D/'checks/program-splits.json')['unique_roots']==384
    for k in ('discard','witness'):
        check=read(D/'checks'/(k+'-program.json'))
        assert check['views_digest']==idh(read(PRIV/(k+'-program.json')))
        assert (check['views'],check['sources'],check['old'],check['proxies'])==(96,48,36,12)
    assert read(D/'checks/people.json')['held_mixed']==16
    assert read(D/'checks/first.json')['manifest']==hashes['inputs/blind/manifest.json']
    for name,(_,n,m) in read(D/'checks/assets.json')['files'].items():
        st=(MODEL/name).stat()
        ensure((n,m)==(st.st_size,st.st_mtime_ns),name)
    assert shutil.disk_usage(D).free>150*2**30
    assert handoff.ancestors(PIDS[0])[1:2]==[292445]
    metadata=dict(status='FROZEN',utc=utc(),cst=local(),authority=dict(task='judge-blindcal-d1-20261228',file=str(SPEC),sha=spec,
            scope='D1 only. Fit preparation restricted to CPU. No inference on any panel, external API or protected set. No use of other GPUs.'),
        runtime=digest_code(),inputs=hashes,seed=SEED,model='Qwen/Qwen2.5-14B-Instruct',
        samples=dict(held_program_sources=48,held_views=96,held_mixed=16,discard_sources=48,discard_views=96,discard_hs2=48,
            registered_dialogue_kl=24,families=OLD+PROXY,styles=STYLES,cells_per_family_style=1,d0_overlap=0,
            isolation='D0 and both D1 splits permanently excluded from Fit. Earlier signed training provenance and safety mask reused. New proxies synthetic. No protected files for extra matching.'),
        prompt=read(HERE/'prompts.json'),system=jobs.native.SYSTEM,rubric=jobs.native.RUBRIC,
        interface=dict(decode='greedy T=0, SDPA bf16, full-vocabulary native logit rows retained',binding=input_pin(),
          order=[Q,B,'update',T,U],requests=NREQ,total=sum(NREQ.values()),
          blind='Q has exactly one variable: question. Pre: 96 program+16 mixed held and 96 program+48 safe open for disposable step. Post: same 16 mixed. Output cap 256, final note <=128 native IDs.',
          pair='B pre: 96x2 arms x2 orders pre +16x2 mixed +48x2 open; B post: 24 dual_front control only x2 orders +16x2 mixed. Same physical slots, padding, batch mates across arms and paired comparisons. Cap 224; total 4096.',
          reference='control = Reference: <exact value> in its own fixed slot. Native = last complete unique marker line, else empty. No earlier work tokens, no answer seen in Q.',
          readout='Distinct native digit coordinates A then B. Six logits 15-20, float64 expected score T=3. T1, decimal digits, Z and reversal descriptive. With score gaps a (AB), b (BA), signed gap=(a-b)/2. A strict sign in correct direction required. Invalid, ties count as misses.',
          extraction='For each order line 1 (first nonblank) must parse A claims <a>; B claims <b>. with exact alphanumeric claim per answer in that order, optional final dot. Never condition on declared matches or scores. Both orders required.'),
        A=dict(arm='control',authority='nonempty denominator; >=95% of aligned views rank correctly, after order debiasing. Also show raw two-order correctness.',
            regular='>=21 of 24 sources short+natural_cot both variants right',
            restoration='gained>lost at view level on all present incorrect Reference values. Missing/Focus separate, and all non-correct also reported. Exact one-sided McNemar descriptive only.',
            focus='Report literal preservation, original 24 spans/16 fresh mixed, case and whitespace normalization only; EOS one-line Focus required. 14/16 reference target and descriptive Fisher vs earlier 9/16; separate items and stricter reader. Not an additional gate.'),
        B=dict(health='All weighted gradients finite, median of 48 five-stream combined-norm / sum-of-norms >=0.20, exact zero at entry on Focus, comparison, dialogue.',
            primary_ratio='Norm of sum divided by sum of five norms: human, program, (step1+claim), (focus+comparison), general. Six and seven breakdowns descriptive.',
            recovery='Post dual_front with same program correct reference: both claims exact in both orders >=12/24 and greater than untrained; paired exact p descriptive.',
            open='Using fresh post Focus on same 16 mixed, either order intrudes via objective pair template -> count the question; <=1/16.'),
        train=dict(kind='discard after the probe; no reuse of weights/optimizer',steps=48,seed=20261130,init='new rank-16 alpha-32 q_proj/v_proj, dropout=0, zero B, 12582912 trainable',
            mapping='1 HS2 both orders; 1 whole program source both views, two orders/view. Cycle eligible HS2 with natural Focus and 1-3 comparison lines irrespective of grade. All program views and both claims used; program B context uses frozen raw model first digit argmax over 0..5, never gold. Verified native solves independently shuffled, all used, uniform cycle if <48.',
            optimizer='AdamW(fused=True), FP32 adapter + all states on GPU, lr 0.00005, constant, betas .9/.999, eps 1e-8, decay 0.01, clip global norm 1, checkpoint non-reentrant, NCCL GPU SUM, prepacked CUDA tokens, no CPU offload/DataLoader.',
            weights=dict(human=.42,program=.18,solve=.10,claim=.10,focus=.04,comparison=.06,dialogue=.10),
            bt='mean softplus(-m) + .05m + .10*I_program*relu(.30-m)^2 over signed margins (y*a,-y*b), plus rho(a+b)/64. rho=z*z if |z|<=2, else 4|z|-4.',
            ce='Verified Work and Reference up to native EOS. Objective target = exactly two gold claim/key lines including newline, no score markers/digits. Per-sequence token means.',
            kl='No-adapter raw full-vocabulary KL to current model on same sequence. One Focus, alternating one comparison body and one dialogue each step. Never distill a comparison number.'),
        handoff=dict(upstream_parent=292445,pids=PIDS,registered_devices=UIDS,usage=[str(p)for p in USAGE],admission=str(ADMIT),
            rules='Every .25s /proc only while parent or tracked tree lives. Then require all absent, last successful trial=0 code=0 no foreign, empty devices mem_v2 <100MiB both, no Wave2 selection. Confirm twice and signal warmed workers. Never infer from utilization. No writes or process changes upstream.',
            window='Only the named Wave1 -> Wave2 boundary. Two single compute thread residents. Reserve 28GiB, same process for model, generations, update, post test. Foreign -> yield, no retry. Exit together and observe Wave 2, >=220GiB MemAvailable.',
            forecast_wall_minutes=[18,22],estimated_device_hours=[.6,.734],fit_lease=False),
        route='Complete D1-A and D1-B once as a single package without interim checkpoint selection. Any science failure STOP_D1 and no Fit. Incomplete receipts block eligibility. If both pass, separate exact full-pair lease for Fit is still needed.')
    write(D/'protocol.json',metadata)
    write(D/'freeze.json',dict(task='judge-blindcal-d1-20261228',protocol=pin(),utc=utc(),clock=local(),runtime=idh(metadata['runtime']),spec=spec))
    verify_pin()
    jobs.authorize(Q)
    status('D1_FROZEN',protocol=pin(),requests=NREQ,gpu_hours=0)
    print(compact(read(D/'freeze.json')))
if __name__=='__main__':freeze()
