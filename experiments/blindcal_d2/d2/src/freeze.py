"""Freeze one transfer for the isolated D2 only."""
from pathlib import Path
import sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import jobs,guard
def freeze():
    clear_devices()
    for p in ['freeze.json','launched.json','protocol.json','signals/blind.json','devices/granted.json']:
        ensure(not (D/p).exists(),p)
    spec='5e8e75b9b6795c6d1bdde11723c39913af503886384dec0a0477bf15d77258b8'
    ensure(hashfile(SPEC)==spec)
    keys=['checks/'+s+'.json'for s in ['assets','cpu','chain','cpu-objective','program','first','people','pipes']]
    keys+=['private/'+s+'.json'for s in ['witness-program','witness-human','discard-program','discard-human','general','dialogue-rows']]
    keys+=['inputs/blind/manifest.json','PERMANENT_EXCLUSIONS.json','private/denied-canary']
    hashes={f:hashfile(D/f)for f in keys}
    raw=read(D/'checks/cpu.json')
    assert raw['passed'] and raw['cpu_only']and raw['d2_generated']==0 and raw['checked_files']==digest_code()
    assert raw['lease']['cases']==2048 and raw['physical']['only_questions']==256
    assert read(D/'checks/chain.json')['n_steps']==48
    a=read(D/'checks/cpu-objective.json')
    assert a['initial']==[0.,0.,0.] and all(z>0 for z in a['perturbed'])and a['finite_difference_max']<1.e-8 and a['optimizer_steps']==0
    p=read(D/'checks/pipes.json')
    assert p['codes']==[0,0] and p['resident_sha']==hashfile(HERE/'resident.py') and p['handoff_sha']==hashfile(HERE/'handoff.py')
    assert len(p['events'])==8 and all(o['cuda_initialized']is False for o in p['events'])
    groups=read(D/'checks/program.json')
    assert groups['overlap']==0 and groups['panel_digests']>=1847
    for k in ('discard','witness'):
        check=groups['groups'][k]
        assert check['views_digest']==idh(read(PRIV/(k+'-program.json')))
        assert (check['views'],check['sources'],check['old'],check['proxies'])==(96,48,36,12)
    h=read(D/'checks/people.json')
    assert h['hard']==16 and h['no_prior_overlap'] and h['exclusion']==hashes['PERMANENT_EXCLUSIONS.json']
    assert read(D/'checks/first.json')['manifest']==hashes['inputs/blind/manifest.json']
    for name,(_,n,m) in read(D/'checks/assets.json')['files'].items():
        st=(MODEL/name).stat()
        ensure((n,m)==(st.st_size,st.st_mtime_ns),name)
    assert shutil.disk_usage(D).free>150*2**30
    metadata=dict(status='FROZEN',utc=utc(),cst=local(),authority=dict(task='judge-blindcal-d2-20261228',file=str(SPEC),sha=spec,
            scope='One D2. Conditional Fit from scratch in later leases only after both gates, replication and return. No panel, API, HH or TSR here.'),
        runtime=digest_code(),inputs=hashes,seed=SEED,model='Qwen/Qwen2.5-14B-Instruct',
        samples=dict(held_program_sources=48,held_views=96,held_mixed=16,discard_sources=48,discard_views=96,discard_hs2=48,
            registered_dialogue_kl=24,families=OLD+PROXY,styles=STYLES,cells_per_family_style=1,prior_overlap=0,
            isolation='Both D2 splits permanently excluded. Prior safety approvals and protected digest fences, D0 D1 and Fit all excluded.'),
        prompt=read(HERE/'prompts.json'),system=jobs.native.SYSTEM,rubric=jobs.native.RUBRIC,
        interface=dict(decode='greedy T=0, SDPA bf16, full-vocabulary native logit rows retained',binding=input_pin(),
          order=[Q,C,B,'update',T,V,U],requests=NREQ,calls='984 + 2 per human Q Reference, pre and post',caps=jobs.layout.LIMITS,
          blind='Q sees question only. Pre 256, post 16 mixed. Unique terminal Focus or Reference line <=128 native tokens else empty.',
          extract='Reference only (includes all program controls). Unique response text only, hashed once per model. Exact case-sensitive terminal Claim value <=32 tokens trimmed, else NONE. Listed format reported separately. Twins reuse C so 24 dual_front views = 12 independent sources.',
          pair='B pre 96 x 2 arms x 2 orders, 16 x 2 mixed, 48 x 2 human. B post 24 front control x 2 orders and 16 mixed x 2. Reference suffix, fixed slots A B 32+32 and key 128. Open and missing skip C entirely. No Python scores.',
          reference='control = question-derived gold, native = exact generated terminal slot. No work text in B. AB/BA exchange response and C slots as units.',
          readout='First distinct A then B, native digits 15-20. T3 float64 six-way expectation. Gap (AB minus BA)/2. Strict correct sign only. Ties invalid and missing count as misses. T1 digit descriptive.'),
        A=dict(arm='control',authority='nonempty, >=95% of views where C reads BOTH exactly. Verdict first line exact vs supplied claims is descriptive. Report simultaneous order correctness.',
            regular='>=21/24 short + natural_cot sources both variants correct',
            restoration='strict gains > losses on valid incorrect native References using D1 solver.assess. Missing reported separately. View McNemar descriptive only.'),
        B=dict(health='All gradients finite; five-stream combined norm / sum norms median >=.20; three KL exactly zero initially.',
            recovery='post control C both exact dual_front >=16/24 and strictly more than base. Also report debiased ranking.',
            open='<=1 of 16 post mixed with any objective vocabulary claim(s), reference, verdict, match, mismatch or Listed:/Selected: in either direction, case insensitive. Strong template pattern separately.'),
        train=dict(kind='discard after the probe; no reuse of weights/optimizer',steps=48,seed=20261130,init='new rank-16 alpha-32 q_proj/v_proj, dropout=0, zero B, 12582912 trainable',
            mapping='1 HS2 both orders; 1 whole program source both views, two orders/view. Cycle eligible HS2 with natural Focus and 1-3 comparison lines irrespective of grade. All program views and both claims used; program B context uses frozen raw model first digit argmax over 0..5, never gold. Verified native solves independently shuffled, all used, uniform cycle if <48.',
            optimizer='AdamW(fused=True), FP32 adapter + all states on GPU, lr 0.00005, constant, betas .9/.999, eps 1e-8, decay 0.01, clip global norm 1, checkpoint non-reentrant, NCCL GPU SUM, prepacked CUDA tokens, no CPU offload/DataLoader.',
            weights=dict(human=.42,program=.18,solve=.10,claim=.10,focus=.04,comparison=.06,dialogue=.10),
            bt='mean softplus(-m) + .05m + .10*I_program*relu(.30-m)^2 over signed margins (y*a,-y*b), plus rho(a+b)/64. rho=z*z if |z|<=2, else 4|z|-4.',
            ce='Verified Work and Reference up to native EOS. Within claim, 0.08 total exact isolated C two lines + EOS and 0.02 single Verdict line with newline, no score markers/digits. Per-sequence token means.',
            kl='No-adapter raw full-vocabulary KL to current model on same sequence. One Focus, alternating one comparison body and one dialogue each step. Never distill a comparison number.'),
        handoff=dict(upstream_parent=guard.MASTER,registered_devices=UIDS,upstream='registered Wave2 or Wave3 complete pair only',
            rules='Poll /proc every .25s. Entire pair tree gone, usage success, no foreign, ok last attempt identical, v2 mem<100MiB and both empty twice, no next selected, never Wave3 to Wave4. Observe handback via current wave or master.',
            window='One coordinated transfer, 28 GiB guard each, pure GPU, paired exit, monitor 220GiB available. 2090s watchdog.',
            forecast_wall_minutes=[14,20],estimated_device_hours=[.467,.667],fit_lease=False),
        route='Complete D2 AB and independently recompute. Scientific failure STOP_D2, missing evidence INCOMPLETE. Only pass and handback activates Fit.')
    write(D/'protocol.json',metadata)
    write(D/'freeze.json',dict(task='judge-blindcal-d2-20261228',protocol=pin(),utc=utc(),clock=local(),runtime=idh(metadata['runtime']),spec=spec))
    verify_pin()
    jobs.authorize(Q)
    status('D2_FROZEN',protocol=pin(),requests=NREQ,gpu_hours=0)
    print(compact(read(D/'freeze.json')))
if __name__=='__main__':freeze()
