"""Offline executable tests of the production entry points. All research outputs are synthetic."""
from pathlib import Path
from contextlib import ExitStack, contextmanager
from unittest.mock import patch
import tempfile,sys,os,math,subprocess,signal,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import shared,packages,budget,lease,driver,audit,recount,verify_fit
from shared import BUNDLE,R,SRC,OLD,PY,GENERATIONS,ORDER,PIN,read,write,sha,seal
from checkpoint_io import validated_checkpoint
from safetensors.torch import save_file
import torch
import gates
torch.set_num_threads(1)
assert not torch.cuda.is_initialized() and os.environ['CUDA_VISIBLE_DEVICES']==''
DATA=BUNDLE/'checks'
UUID='GPU-00000000-0000-0000-0000-000000000001'
cases={}
def testcase(fn):
    start=time.monotonic()
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        root=Path(tmp)
        with ExitStack() as stack:
            for mod in (shared,packages,budget,lease,driver,audit,recount,verify_fit):
                stack.enter_context(patch.object(mod,'F',root))
            for d in ('working','checks','logs','leases','decisions','teacher','steps','checkpoints','smoke'):
                (root/d).mkdir()
            result=fn(root)
    cases[fn.__name__]=dict(passed=True,wall_seconds=time.monotonic()-start,evidence=result)
    print('PASS',fn.__name__,flush=True)
def rejects(fn,kind=(AssertionError,ValueError,RuntimeError)):
    try:fn()
    except kind:return
    raise AssertionError('accepted invalid fixture')
@testcase
def provenance(root):
    rec=packages.verify_archive()
    assert rec['files']==119 and rec['base_files']==17 and read(OLD/'summary.json')['route']=='INCOMPLETE'
    return dict(**rec,original_files=len(shared.files(OLD)),original_fit=0)
@testcase
def original_packages(root):
    import numpy as np
    out={}
    for stage in ('raw-held','cal-held','prefix','dialogue'):
        packages.prepare_grade(stage)
        entries=shared.request_list(stage);path=shared.stage_input(stage)
        ids=np.memmap(path/'ids.bin',dtype='<i4',mode='r');m=np.memmap(path/'mask.bin',dtype='u1',mode='r')
        for r,rep in entries:
            i,n=r['offset'],r['length'];mm=m[i:i+n].tolist()
            assert shared.layout_hash(ids[i:i+n].tolist(),mm)==r['layout']
            assert mm.count(0)==(0 if stage=='dialogue' else 1184)
            assert n+(384 if stage=='dialogue' else 10)<=4096
        out[stage]=len(entries)
    assert not (root/'packages/public').exists() and not (root/'packages/pool').exists()
    return out
@testcase
def active_schedule(root):
    from fractions import Fraction
    from collections import Counter
    schedule=read(R/'private/blocks.json')
    subjects=[h for b in schedule for h in b['human']]
    active=[h for h in subjects if h['mask']]
    assert len(subjects)==5108 and len(active)==5105 and [b['step'] for b in schedule]==list(range(1,1278))
    assert {h['row'] for h in subjects if not h['mask']}=={2045,7637,8237}
    prog=[(i,b['program']) for i,b in enumerate(schedule) if b['program']]
    assert [i for i,k in prog]==[(2*j+1)*1277//1536 for j in range(768)] and len({k for i,k in prog})==768
    kinds=Counter(b['kl'][0] for b in schedule);assert kinds==dict(dialogue=639,score=638)
    weights=shared.protocol()['fit']['active_coefficients']
    assert [Fraction(weights[k])*n/1277 for k,n in [('program',768),('dialogue',639),('score',638)]]==[Fraction(1,5),Fraction(1,10),Fraction(1,10)]
    return dict(slots=5108,active=len(active),programs=len(prog),steps=len(schedule),anchors=kinds)
@testcase
def decode_cursor_and_atomic_hit(root):
    from generate import greedy_rows,hit
    expected={'protocol':PIN,'stage':'raw-held','key':'fixture'}
    cap=10;xs=[42,0,87];mm=[1,0,1]
    def walk(targets):
        calls=[]
        def supply(cur,pos,length):
            calls.append((cur,list(pos),length))
            return 'fixture-logit-row',targets[len(calls)-1]
        ids,rows=greedy_rows(xs,mm,cap,supply)
        assert len(rows)==len(calls)==len(ids)
        assert calls[0]==(xs,[0,1,2],3)
        for j in range(1,len(ids)):assert calls[j]==([ids[j-1]],[len(xs)+j-1],len(xs)+j)
        return ids
    assert walk([456,151645,19])==[456,151645] and walk([456]*10)==[456]*10
    f=root/'row';r=root/'receipt';f.write_bytes(b'fixture logits')
    assert not hit(r,f,expected);write(r,dict(**expected,logits_sha256=sha(f)));assert hit(r,f,expected)
    rejects(lambda:hit(r,f,dict(expected,stage='cal-held')));f.write_bytes(b'broken');rejects(lambda:hit(r,f,expected))
    return dict(native_eos=True,cap=True,real_mask_and_absolute_positions=True,skip_exact_commit=True,corrupt_binding_rejected=True)
@testcase
def raw_readout(root):
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(shared.BASE,local_files_only=True,trust_remote_code=False)
    entry='raw-held';key='fixture';path=shared.stage_input(entry)
    stream=tok.encode('Score: 4',add_special_tokens=False)+[151645]
    v=torch.full((len(stream),152064),-24.,dtype=torch.float32)
    for n,t in enumerate(stream):v[n,t]=12.
    with patch.dict(GENERATIONS,{entry:('held',1,1)}):
        packages.put_package(path,[(key,[300,10,40],[1,0,1])],[key])
        pack=root/'checks/package-held.json'
        write(pack,dict(files=shared.files(path),requests=2,protocol=PIN))
        for r,repeat in shared.request_list(entry):
            d=shared.output_dir(entry)/shared.request_id(r,repeat);d.mkdir(parents=True)
            save_file({'logits':v},str(d/'logits.safetensors'))
            write(d/'receipt.json',dict(key=key,repeat=repeat,layout=r['layout'],stage=entry,model=shared.model_hash(entry),protocol=PIN,package_sha256=sha(pack),cap=10,logits_sha256=sha(d/'logits.safetensors'),stop='EOS',output_ids=stream,elapsed=.25))
        res=audit.audit_raw(entry);item=res[key]
        assert item['digit']==4 and item['Z']>.999 and abs(item['u']-4)<1e-8
        assert audit.audit_raw(entry)==res
        audit.intact_raw(entry)
        bad=shared.output_dir(entry)/('r-'+key)/'logits.safetensors';damaged=v.clone();damaged[0,0]+=.125;save_file({'logits':damaged},str(bad))
        rr=read(bad.parent/'receipt.json');rr['logits_sha256']=sha(bad);write(bad.parent/'receipt.json',rr)
        rejects(lambda:audit.audit_raw(entry));rejects(lambda:audit.intact_raw(entry))
    miss=tok.encode('Score: 40',add_special_tokens=False);assert audit.score_row(tok,miss,v)['u'] is None
    sample=tok.encode('Score: 2\nScore: 5',add_special_tokens=False)
    assert audit.score_row(tok,sample,torch.zeros(len(sample),152064))['digit']==2
    return dict(first_digit=4,full_vocabulary=152064,repeats_bitwise_checked=True,corrupt_repeat_rejected=True,miss_is_absent=True)
@testcase
def optimizer_receipts(root):
    from fractions import Fraction
    from kl import self_kl
    from torch.nn import functional as nnf
    h=[dict(position=i,row=100+i,mask=int(i!=1),weight=[3,2],winner_slot=i%2) for i in range(4)]
    prog={'p':dict(keys=['p0','p1'],winner_slot=1)}
    b=dict(human=h,program='p',kl=['score','anchor'],step=1);r=[];raw={}
    for j,s in enumerate(h+[prog['p']]):
        if j==1:
            r.append(dict(kind='human',position=1,row=101,mask=0,forwards=0,term=0.));continue
        u=[];kind='human' if j<4 else 'program';w=s['winner_slot']
        for side in (0,1):
            v=torch.zeros(152064,dtype=torch.float32);v[15:21]=torch.linspace(-side,1+j,6)
            raw[(f'human_{j}_' if j<4 else 'program_')+str(side)]=v
            u.append(float(v[15:21].double().softmax(-1)@torch.arange(6,dtype=torch.float64)))
        c=float(Fraction(3,5)*Fraction(3,2)/4) if j<4 else 1277/3840
        loss=float(nnf.softplus(torch.tensor(u[1-w]-u[w],dtype=torch.float64)))
        extra=dict(position=j,row=100+j,mask=1) if j<4 else dict(id='p')
        r.append(dict(**extra,kind=kind,winner=w,keys=([f'{j:04}-{i}' for i in (0,1)] if j<4 else ['p0','p1']),coefficient=c,u=u,loss=loss,term=c*loss))
    teacher=torch.linspace(-2.,2.,152064)[None,:];live=teacher.clone();live[:,::5]+=.1;raw['kl_live']=live
    assert float(self_kl(teacher,teacher))==0
    c=1277/6380;kl=float(self_kl(live,teacher));r.append(dict(kind='score',id='anchor',coefficient=c,loss=kl,term=c*kl))
    target=root/'teacher/one.safetensors';save_file({'logits':teacher},str(target));cache={('score','anchor'):target}
    d=root/'steps/0001';d.mkdir();save_file(raw,str(d/'logits.safetensors'))
    receipt=dict(terms=r,step=1,preclip=1.,raw_sha256=sha(d/'logits.safetensors'),loss=sum(x['term'] for x in r))
    write(d/'receipt.json',receipt);verify_fit.compare_step(d,b,cache,prog);receipt['terms'][0]['coefficient']*=4/3;write(d/'receipt.json',receipt)
    rejects(lambda:verify_fit.compare_step(d,b,cache,prog))
    cp=root/'checkpoints/0064';(cp/'adapter').mkdir(parents=True);save_file({'fixture':torch.tensor([1.5])},str(cp/'adapter/adapter_model.safetensors'))
    torch.save({'step':64,'optimizer':{'fixture':torch.tensor([1.,2.])},'cpu_rng':torch.get_rng_state()},cp/'state.pt')
    bind={'protocol':PIN,'uuid':UUID};write(cp/'commit.json',dict(binding=bind,step=64,files=shared.files(cp)))
    validated_checkpoint(cp,bind);rejects(lambda:validated_checkpoint(cp,dict(binding='changed')))
    (cp/'state.pt').write_bytes(b'corrupt');rejects(lambda:validated_checkpoint(cp,bind))
    return dict(kl_zero=True,positive_kl=kl,loss_terms=len(r),modified_coefficient_rejected=True,optimizer_corruption_rejected=True)
@testcase
def cpu_checkpoint_roundtrip(root):
    from checkpoint_io import save_optimizer_rng,restore_optimizer_rng
    import random
    import numpy as np
    class LocalDeviceRng:
        def __init__(self):self.generator=torch.Generator(device='cpu').manual_seed(423)
        def get_rng_state_all(self):return [self.generator.get_state()]
        def set_rng_state_all(self,s):
            assert len(s)==1;self.generator.set_state(s[0])
    device=LocalDeviceRng();w=torch.nn.Parameter(torch.tensor([.2,.3]))
    opt=torch.optim.AdamW([w],lr=5e-5)
    opt.state[w]=dict(step=torch.tensor(64.),exp_avg=torch.tensor([.1,-.2]),exp_avg_sq=torch.tensor([.01,.04]))
    def next_values():return (random.random(),float(np.random.random()),torch.rand(1).item(),torch.rand(1,generator=device.generator).item())
    f=root/'state.pt';save_optimizer_rng(f,64,'next-row',opt,device)
    draws=next_values();opt.state[w]['exp_avg'].zero_();opt.param_groups[0]['lr']=1.
    rejects(lambda:restore_optimizer_rng(f,63,'next-row',opt,device))
    restore_optimizer_rng(f,64,'next-row',opt,device)
    assert draws==next_values() and opt.param_groups[0]['lr']==5e-5 and torch.equal(opt.state[w]['exp_avg'],torch.tensor([.1,-.2]))
    return dict(optimizer_tensor_bitwise=True,python_numpy_torch_fixture_rng_bitwise=True,wrong_cursor_rejected=True,optimizer_updates=0)
@testcase
def gate_boundaries(root):
    pairs=[];scores=[{}, {}, {}]
    # Exact inclusive thresholds. 42/48 of each of the four carriers.
    for i in range(192):
        style=['dual_front','dual_back','short','natural_cot'][i//48]
        for v in range(2):
            target=(i+v)%2;keys=[f'{i}/{v}/{j}' for j in (0,1)]
            pairs.append(dict(source=str(i),keys=keys,style=style,label_type='discrete' if (i//48)%2==0 else 'numeric',winner_slot=target))
            for m,table in enumerate(scores):
                ok=i%48<42 and (m==2 or not (i<22))
                for j,k in enumerate(keys):table[k]=(4. if j==(target if ok else 1-target) else 2.,.99)
    auth,metrics=gates.closed(pairs,*scores);ind,other=recount.closed(pairs,scores)
    assert (auth,ind)==('REGRESSION','NEXT') and other['counts']==[168,84,84,42] and other['net']==[22,22]
    for k in pairs[0]['keys']:scores[1][k]=scores[2][k]
    for k in pairs[1]['keys']:scores[1][k]=scores[2][k]
    assert gates.closed(pairs,*scores)[0]==recount.closed(pairs,scores)[0]=='STOP_CLOSED'
    first=next(iter(scores[2]));scores[2][first]=(2.,.49)
    assert gates.closed(pairs,*scores)[0]==recount.closed(pairs,scores)[0]=='STOP_CLOSED_INSTRUMENT'
    labs=[];sc={};strata={}
    for i in range(291):
        pub=i<287;k=f'hs2-{i:04}' if pub else f'anchor-{i-286}';w=i%2
        labs.append(dict(id=k,category='public' if pub else 'anchor',near=i<73,short=i<115,direct_winner=w,original_correct=i%2==0,correct=i%4!=3))
        for j in (0,1):sc[k+'_'+str(j)]=(4. if j==w else 0.,.99)
        if pub:strata[k]=dict(stratum=['open','closed','mixed'][i%3])
    ok,m,interval=gates.regression(labs,sc,strata);result,independent=recount.regression(labs,sc)
    assert ok and result=='NEXT' and independent['lower']==[m['base_lo'],m['cal_lo']]
    pool=[[(0. if j==0 else ((.1 if i<8 else .05) if i<12 else 0.),.99,f'{i} answer {j}') for j in range(7)] for i in range(16)]
    assert gates.pool(pool) and recount.pool(pool)[1]==dict(legal=12,wide=8)
    pool[0]=[(u,z,(' '*2500+'x' if j else t)) for j,(u,z,t) in enumerate(pool[0])]
    assert not gates.pool(pool) and recount.pool(pool)[0]=='STOP_POOL'
    return dict(closed_inclusive=other,public_CI_lower=independent['lower'],groups_on_cutoff=[12,8],failed_21_net=True,failed_low_Z=True)
@testcase
def resource_bounds(root):
    p=shared.protocol();initial=budget.forecast(0)
    assert abs(initial['projected_total_s']-p['budget']['projected_seconds'])<1e-8 and initial['eligible']
    assert not budget.forecast(28800-initial['projected_total_s']+1)['eligible']
    much_slower=budget.estimate(p,100,set(),{},dict(raw=7.),None);assert not much_slower['eligible']
    assert budget.storage_admission(root)['eligible']
    a=dict(start_monotonic=time.monotonic()-2,charged_seconds=3.,end='done');write(root/'leases/1.json',a)
    second=dict(start_monotonic=time.monotonic()-1,last_charged_seconds=2.,end=None);write(root/'leases/2.json',second)
    assert 5<=budget.ledger()['gpu_seconds']<6
    return dict(static_gpu_seconds=initial['projected_total_s'],hard_limit=28800,reserve=60,insufficient_budget_raises=True,disk=budget.storage_admission(root))
@testcase
def lease_without_device(root):
    # Stub only the device observation, child entry and its executable. This runs a real
    # short-lived CPU child through the production supervisor, logging and finally clause.
    src=root/'mock';src.mkdir();(src/'generate.py').write_text("print('CPU fixture; no model or device')\n")
    assert not torch.cuda.is_initialized()
    arch=root/'checks/launch.json';write(arch,dict(uuid=UUID,protocol=PIN))
    idle=([UUID,'A800','40960','40500','0'],set())
    with patch.object(lease,'SRC',src),patch.object(lease,'device',return_value=idle),patch.object(lease,'PY',Path(sys.executable)):
        old={s:signal.getsignal(s) for s in (signal.SIGTERM,signal.SIGINT,signal.SIGALRM)}
        try:lease.supervise('raw-held',UUID)
        finally:
            for s,v in old.items():signal.signal(s,v)
    ledger=budget.ledger();assert len(ledger['leases'])==1 and ledger['leases'][0]['exit_code']==0
    with patch.object(lease,'device',return_value=(idle[0],{100})):
        rejects(lambda:lease.supervise('cal-held',UUID))
    with patch.object(lease,'device',return_value=idle),patch.object(lease,'forecast',return_value={'eligible':False}):
        rejects(lambda:lease.supervise('cal-held',UUID))
    assert len(budget.ledger()['leases'])==1
    # Simulate a killed supervisor. Reconciliation charges the upper bound and
    # rejects a still-live former child before touching its record.
    f=root/'leases/fault.json';write(f,dict(end=None,tag='fault',start_monotonic=time.monotonic()-3,start_epoch=time.time()-3,boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),uuid=UUID,worker_pid=123,stage='cal-held'))
    with patch.object(driver,'device',return_value=(idle[0],{123})):
        rejects(driver.settle_orphans)
    with patch.object(driver,'device',return_value=idle):driver.settle_orphans()
    assert read(f)['charged_seconds']>=3. and read(f)['exit_code'] is None
    return dict(cpu_stub_exit=0,foreign_PID_rejected=True,budget_rejected=True,orphan_conservatively_charged=True,real_device_operations=0)
@testcase
def resume_and_gating(root):
    seen=[];launched=[]
    def run_stub(cmd,**kwargs):
        stage=cmd[-2];launched.append(stage)
        write(root/'leases'/(stage+'.json'),dict(tag=stage,stage=stage,end='fixture',exit_code=0,error=None,charged_seconds=0,uuid=UUID))
        return subprocess.CompletedProcess(cmd,0)
    def metric(stage):
        seen.append(stage)
        for x in ('-values','-seal'):write(root/'checks'/(stage+x+'.json'),dict(stage=stage,fixture=True))
        return ('STOP_D0' if stage=='cal-held' else 'NEXT'),{'fixture':True}
    with patch.object(driver,'intact_raw'),patch.object(driver,'verify_archive',return_value={'runtime':'synthetic'}),patch.object(driver,'prepare_grade'),patch.object(driver,'decision',side_effect=metric),patch.object(driver.subprocess,'run',side_effect=run_stub):
        # Successful lease with coordinator interrupted before the CPU seal.
        write(root/'leases/raw-held.json',dict(stage='raw-held',tag='raw-held',end='fixture',exit_code=0,error=None,charged_seconds=0))
        write(root/'checks/launch.json',dict(uuid=UUID,protocol=PIN,runtime='synthetic'))
        driver.run(UUID,-1);before=sha(root/'summary.json');driver.run(UUID,-1)
        assert seen==['raw-held','cal-held'] and launched==['cal-held']
        assert sha(root/'summary.json')==before and read(root/'summary.json')['fit_count']==0
        record=root/'checks/raw-held-seal.json';write(record,{'tampered':True});rejects(lambda:driver.run(UUID,-1))
    for stop,route in [('terminal-held','STOP_CLOSED'),('regression','STOP_REGRESSION'),('pool','STOP_POOL'),('pool','REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY')]:
        rows={}
        for stage in ORDER:
            assert driver.next_action(rows)==stage
            rows[stage]={'route':route if stage==stop else 'NEXT'}
            if stage==stop:break
        assert driver.next_action(rows)==route
    return dict(launches=launched,computed=seen,closed_seals_reused=True,tamper_rejected=True,skipped_downstream=True,stop_summary_sha256=before)
@testcase
def physical_fit_staging(root):
    # Only fixture digits and EOS occupy the dynamic slots. Physical inputs and
    # schedule are the pinned assets; these disposable prefixes can never enter run/.
    packages.prepare_grade('prefix')
    slots=shared.request_list('prefix')
    write(root/'checks/prefix-values.json',{r['key']:dict(prefix=[7,8,9]) for r,repeat in slots if not repeat})
    prompts=read(R/'private/dialogue-prompts.json')
    for k in prompts:write(shared.output_dir('dialogue')/('u-'+k)/'receipt.json',dict(output_ids=[151645],stop='EOS'))
    packages.prepare_fit_inputs();packages.prepare_fit_inputs()
    d=root/'inputs';batch=read(d/'blocks.json');plan=read(d/'smoke-plan.json')
    assert len(read(d/'program.json'))==1536 and len(read(d/'bt.json'))==10210 and len(read(d/'dialogue.json'))==24 and len(read(d/'score.json'))==24
    assert len(plan['bins'])==1277 and len(set(plan['quartiles']))==4 and len(plan['masked_blocks'])==3
    assert read(root/'checks/fit-inputs.json')['files']==shared.files(d)
    return dict(human_directions=10210,program_directions=1536,quartile_steps_with_synthetic_prefix=plan['quartiles'],masked_blocks=plan['masked_blocks'],dialogue_rows_synthetic_only=24)
@testcase
def coordinator_full_path(root):
    launched=[];ready=[];metrics=[]
    def worker(cmd,**kwargs):
        stage=cmd[-2];launched.append(stage)
        write(root/'leases'/(stage+'.json'),dict(stage=stage,end='fixture',exit_code=0,error=None,charged_seconds=0))
        if stage=='anchors':write(root/'teacher/index.json',{'fixture':1})
        if stage=='smoke':
            for f in ('gradients.json','continuous.json','checkpoint-time.json','peak.json'):write(root/'smoke'/f,dict(headroom=2**30))
        if stage=='restore':write(root/'smoke/restored.json',{})
        if stage=='fit':
            assert (root/'checks/fit-admission.json').exists()
            write(root/'checkpoints/fit-origin.json',{'fixture':True})
            write(root/'checks/step-audit.json',{'fixture':True})
            write(root/'checkpoints/1277/commit.json',{'step':1277})
        return subprocess.CompletedProcess(cmd,0)
    def prepare(stage):
        if stage=='regression':assert driver.completed('terminal-held')['route']=='NEXT'
        if stage=='pool':assert driver.completed('regression')['route']=='NEXT'
        ready.append(stage)
    def gate(stage):
        metrics.append(stage)
        for x in ('-values','-seal'):write(root/'checks'/(stage+x+'.json'),dict(stage=stage,fixture=True))
        if stage=='terminal-held':write(root/'checks/closed-source-results.json',{'fixture':True})
        if stage=='regression':
            return 'NEXT',{'metrics':dict(mechanical=4,short=65,near=49,long=146,strict=232,base_lo=.01,cal_lo=0.)}
        if stage=='pool':return 'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY',dict(legal=12,wide=8)
        return 'NEXT',{'fixture':True}
    with patch.object(driver,'intact_raw'),patch.object(driver,'verify_archive',return_value={'runtime':'synthetic'}),patch.object(driver,'prepare_grade',side_effect=prepare),patch.object(driver,'decision',side_effect=gate),patch.object(driver.subprocess,'run',side_effect=worker),patch.object(driver,'prepare_fit_inputs'),patch.object(driver,'admission',return_value={'route':'ONE_FIT'}),patch.object(driver,'terminal',return_value={'steps':1277}),patch.object(verify_fit,'teachers',return_value={i:i for i in range(48)}):
        driver.run(UUID,-1);driver.run(UUID,-1)
    assert launched==list(ORDER) and ready==metrics==[k for k in ORDER if k in GENERATIONS]
    final=read(root/'summary.json')
    assert final['fit_count']==1 and final['committed_step']==1277 and final['route']=='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    return dict(simulated_actions=launched,final=final['route'],duplicate_launches=0)
@testcase
def cli_and_isolation(root):
    proc=subprocess.run([str(BUNDLE/'run.sh'),'--help'],capture_output=True,text=True,check=True)
    assert '--gpu-uuid' in proc.stdout
    for args in [[],['--gpu-uuid','0'],['--gpu-uuid',UUID+',1']]:
        r=subprocess.run([str(BUNDLE/'run.sh'),*args],capture_output=True,text=True);assert r.returncode==2
    r=subprocess.run([str(PY),'-IB',str(BUNDLE/'tests/offline-import.py'),str(root)],capture_output=True,text=True)
    assert r.returncode==0,r.stderr
    for s in ORDER:assert (SRC/lease.worker_script(s)).is_file()
    for f in sorted([*SRC.glob('*.py'),*(BUNDLE/'tests').glob('*.py')]):compile(f.read_text(),str(f),'exec')
    return dict(entry_arguments_checked=True,syntax_files=len(list(SRC.glob('*.py')))+len(list((BUNDLE/'tests').glob('*.py'))),library_isolation=r.stdout.strip(),cuda_initialized=torch.cuda.is_initialized())
shared.old_intact()
assert not torch.cuda.is_initialized() and not (BUNDLE/'run').exists()
write(DATA/'cpu-verification.json',dict(status='CPU_FIXTURES_PASSED',protocol=PIN,cases=cases,total=len(cases),real_gpu_seconds=0,research_forwards=0,model_loads=0,training_steps=0,external_api_calls=0,live_run_root_created=False,runtime_sha256=sha(DATA/'source-hashes.json'),test_sha256=sha(Path(__file__)),old_formal=shared.files(OLD)))
