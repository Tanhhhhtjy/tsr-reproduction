"""Isolated single-GPU training and diagnostic workers for the accepted ScoreCal schedule."""
from paths import *
import ctypes,signal,random,math,contextlib
from fractions import Fraction
stage=sys.argv[1]
assert os.environ['CUDA_VISIBLE_DEVICES'].startswith('GPU-') and os.getppid()==int(os.environ['LEASE_PID'])
assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==int(os.environ['LEASE_PID'])
split=stage.endswith('_split') or (stage=='fit' and (RUN/'training/drift_split/result.json').exists())
kind=stage.removesuffix('_split')
job=RUN/'training'/stage;job.mkdir(exist_ok=True,parents=True)
teacher=RUN/'training'/('teacher_split' if split else 'teacher');teacher.mkdir(exist_ok=True)
smoke=RUN/'training'/('kernelcheck_split' if split else 'kernelcheck')
formal=RUN/'fit';formal.mkdir(exist_ok=True)
plan=RUN/'fit-inputs'/('split.json' if split else 'original.json')
p=spec();proof=read(plan)
signed=read(RUN/'checks/cache-rows.json')
admission=read(RUN/'checks/numerical-admission.json')
assert admission['protocol']==PIN and admission['route']=='NUMERICAL_PASS'
assert admission['binding_sha']==filehash(RUN/'fit-inputs/score-bindings.json')
assert admission['plan_sha']==filehash(RUN/'fit-inputs/original.json')
bindings=read(RUN/'fit-inputs/score-bindings.json')
sys.path.insert(0,str(DIRECT/'resume/src'))
from isolate import restrict
sandbox=[SRC,HOME/'src',V/'src',BASE,ENV,plan,job,teacher,RUN/'inputs/bank',RUN/'inputs/witness',smoke,formal,RUN/'work'/os.environ['CUDA_VISIBLE_DEVICES']]
if kind=='drift':
    filter_file=ROOT/'writing/superaris/judge-verify-cal-20261207/FILTER_SPEC.md'
    assert filehash(filter_file)=='9e4a3a06dfa559c5636ae7a297c9b1f4e48d725a7788ce917d138c64ba937e6f'
    sandbox.append(filter_file)
if kind=='fit':
    previous=read(RUN/'training'/('drift_split' if split else 'drift')/'result.json')
    assert previous['route'] in ('ALLOW_FROM_ZERO_SPLIT','ALLOW_FROM_ZERO_ORIGINAL')
# Only score rows of the 64 predetermined training replay directions are needed here.
replaykeys=[k for a in proof['replay'] for k in a['keys']]
for k in replaykeys:
    q=proof['rows'][k]['rowfile']
    if q:sandbox.append(Path(q))
restrict(['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,DIRECT/'resume/src/kl.py',*sandbox])
try:(V/'data/held-mapping.json').open('rb')
except PermissionError:pass
else:raise PermissionError('isolation canary')
import torch,numpy as np
from transformers import AutoModelForCausalLM
from transformers.cache_utils import DynamicCache
from peft import LoraConfig,get_peft_model
from safetensors.torch import load_file,save_file
from tokenizers import Tokenizer
sys.path.insert(0,str(HOME/'src'))
from core import expected_score,spans,gradient_review,tensor_hash
from checkpoint import commit,restore
from frozen_kl import self_kl
from drift import measure
from rules import utility
def beat(action,**details):save(job/'heartbeat.json',{**details,'utc':utc(),'action':action})
def sig(params):
    h=hashlib.sha256()
    for n,t in sorted(params):h.update(n.encode());h.update(t.detach().contiguous().reshape(-1).cpu().view(torch.uint8).numpy().tobytes())
    return h.hexdigest()
torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
seed=p['fit']['seed'];random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
beat('load raw Qwen')
net=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
net.config.use_cache=False;net.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
model=get_peft_model(net,LoraConfig(target_modules=['q_proj','v_proj'],r=16,lora_alpha=32,lora_dropout=0,bias='none',task_type='CAUSAL_LM')).train()
params={n:t for n,t in model.named_parameters() if t.requires_grad}
assert len(params)==192 and sum(t.numel() for t in params.values())==12582912
assert all(t.dtype==torch.float32 and any(z in n for z in ('.q_proj.','.v_proj.')) for n,t in params.items())
assert all(not t.count_nonzero().item() for n,t in params.items() if 'lora_B' in n)
init=sig(params.items());assert init==p['model']['fresh_initial_cpu_trainable_hash']
opt=torch.optim.AdamW(list(params.values()),lr=5e-5,betas=(.9,.999),eps=1e-8,weight_decay=.01)
co={k:float(Fraction(v)) for k,v in proof['coefs'].items()};blocks=proof['blocks'];rows=proof['rows'];dialog=proof['dialogue']
arrays={}
for pack in ('witness','bank'):
    d=RUN/'inputs'/pack
    arrays[pack]=read(d/'index.json'),np.memmap(d/'ids.bin','<i4','r'),np.memmap(d/'mask.bin','u1','r')
tok=Tokenizer.from_file(str(BASE/'tokenizer.json'));decode=lambda x:tok.decode(x,skip_special_tokens=False)
def layout(k,continuation=()):
    rec=rows[k];index,x,m=arrays[rec['package']];r=index[k];off,n=r['offset'],r['n']
    return x[off:off+n].tolist()+list(continuation),m[off:off+n].tolist()+[1]*len(continuation)
class BadBinding(Exception):pass

def score_input(k):
    r=rows[k];j=r['coords']['mark'];assert j is not None
    return layout(k,r['ids'][:j])
def project(xm,last,score_key=None):
    x,m=xm;assert len(x)==len(m)<=8192 and 0<last<=len(x)
    def tt(v):return torch.tensor(v,device='cuda',dtype=torch.long)[None]
    ids,mask,pos=tt(x),tt(m),torch.arange(len(x),device='cuda')[None]
    if score_key is not None:
        assert last==1
        actual=hashbytes(ids[0].cpu().numpy().astype('<i4').tobytes()+mask[0].cpu().numpy().astype('u1').tobytes()+pos[0].cpu().numpy().astype('<i4').tobytes())
        if actual!=bindings[score_key]:raise BadBinding(score_key)
    with torch.autocast('cuda',torch.bfloat16):
        return model(input_ids=ids,attention_mask=mask,position_ids=pos,use_cache=False,num_logits_to_keep=last).logits[0]
def anch_input(stream,k):
    if stream=='dialogue':
        a=dialog[k];n=len(a['target']);x=a['prefix']+a['target'][:-1];return (x,[1]*len(x)),n
    r=rows[k];n=r['coords']['body_end'];assert n
    return layout(k,r['ids'][:n-1]),n
def bankfile(stream,k):return teacher/(stream+'-'+k+'.safetensors')
def teach(stream,k):return load_file(str(bankfile(stream,k)),device='cuda:0')['logits']
anchors=[('open_kl',k) for k in proof['anchors']]+[('dialogue',k) for k in dialog]+[('program_kl',k) for k in proof['extra'] or []]
def anchors_test():
    rec=[]
    with torch.no_grad():
        for j,(s,k) in enumerate(anchors):
            beat('teacher and zero-increment comparison',done=j,total=len(anchors));arg=anch_input(s,k)
            with model.disable_adapter():raw=project(*arg)
            live=project(*arg);kl=float(self_kl(live,raw));equal=torch.equal(raw,live)
            if not equal or kl!=0:return dict(route='STOP_D0_ZERO_FIT',reason='initial KL or exact native rows failed',key=k,kl=kl,equal=equal)
            f=bankfile(s,k);tmp=f.with_suffix('.part');save_file({'logits':raw.cpu().contiguous()},str(tmp));tmp.replace(f)
            l=live[:1].clone().float();l[:,::7]+=.125
            sensitivity=float(self_kl(l,raw[:1]));assert sensitivity>0
            rec.append(dict(stream=s,key=k,length=arg[1],kl=kl,sensitivity=sensitivity,row_hash=tensor_hash(raw),file_sha=filehash(f)))
    save(teacher/'index.json',rec);return dict(route='ANCHORS_PASS',n=len(rec),initial=init,teacher_sha=filehash(teacher/'index.json'),next='replay, gradient, memory')
def allgrad():
    return torch.cat([(v.grad.detach() if v.grad is not None else torch.zeros_like(v)).reshape(-1) for v in params.values()])
def term_pair(keys,w,c):
    # Rematerialize one candidate at a time. Both scored logits and every derivative
    # refer to the same parameter state; no optimizer step occurs inside the pair.
    with torch.no_grad():
        raw=[project(score_input(k),1,score_key=k)[0] for k in keys]
        u=[expected_score(v,3) for v in raw]
        gap=u[w]-u[1-w]
        loss=torch.nn.functional.softplus(-gap)
        derivative=-c*torch.sigmoid(-gap)
    for i,k in enumerate(keys):
        live=project(score_input(k),1,score_key=k)[0]
        assert torch.equal(live.detach(),raw[i])
        (expected_score(live,3)*(derivative if i==w else -derivative)).backward()
    return dict(keys=keys,winner_slot=w,coef=c,loss=float(loss),u1=[float(expected_score(v,1)) for v in raw],u3=[float(x) for x in u],row_sha=[tensor_hash(v) for v in raw])

def update(b,step,diagnose=False):
    t=time.monotonic();opt.zero_grad(set_to_none=True)
    gs={};stats=[];sat=[];s1=[];s3=[]
    for stream in ('human','program',b['kl'][0]):
        if diagnose:opt.zero_grad(set_to_none=True)
        if stream=='human':
            terms=[([f"{h['position']:04d}-{j}" for j in range(2)],h['winner_slot'],co['human']*float(Fraction(*h['weight']))/4) for h in b['human'] if h['active']]
        elif stream=='program':
            terms=[(proof['pairs'][v]['keys'],proof['pairs'][v]['winner_slot'],co['program']) for v in b['program']]
        else:terms=[]
        for keys,w,c in terms:
            before=allgrad() if diagnose else None
            row=term_pair(keys,w,c);stats.append({**row,'stream':stream})
            if diagnose:
                g=(allgrad()-before).cpu()
                masks=[max(row[f'u{tau}'])>=4.99 for tau in (1,3)];s1.append(masks[0]);s3.append(masks[1])
                if any(masks):sat.append((masks,g))
        if stream not in ('human','program'):
            k=b['kl'][1];target=teach(stream,k);live=project(*anch_input(stream,k));v=self_kl(live,target);(co[stream]*v).backward()
            stats.append(dict(stream=stream,key=k,loss=float(v.detach()),coef=co[stream],row_sha=tensor_hash(live)))
        if diagnose:gs[stream]=allgrad().cpu()
    diag=None
    if diagnose:
        total=sum(gs.values());norms={k:g.double().norm().item() for k,g in gs.items()};tn=total.double().norm().item()
        def dot(a,b):return a.double().dot(b.double()).item()
        cosine=dot(gs['human'],gs['program'])/(norms['human']*norms['program']) if norms['human']*norms['program'] else None
        diag=dict(ratio=tn/max(1e-30,sum(norms.values())),cosine=cosine,norms=norms,clip=min(1,1/(tn+1e-6)),saturation={'tau1_either':sum(s1),'tau3_either':sum(s3),'directions_tau1':sum(u>=4.99 for v in stats for u in v.get('u1',[])),'directions_tau3':sum(u>=4.99 for v in stats for u in v.get('u3',[])),'both_tau1':sum(min(v['u1'])>=4.99 for v in stats if 'u1'in v),'both_tau3':sum(min(v['u3'])>=4.99 for v in stats if 'u3'in v),'grad_norms':[g.norm().item() for _,g in sat],'projection_on_total':[dot(g,total)/max(1e-30,tn*tn) for _,g in sat]})
        diag['pairwise_stream_cosines']={a+'/'+b:(dot(gs[a],gs[b])/(norms[a]*norms[b]) if norms[a]*norms[b] else None) for i,a in enumerate(gs) for b in list(gs)[i+1:]}
        for j,tau in enumerate((1,3)):
            selected=[g for masks,g in sat if masks[j]]
            part=sum(selected,torch.zeros_like(total))
            diag['saturation'][f'tau{tau}_weighted_group']=dict(n=len(selected),weighted_norm=part.double().norm().item(),norm_relative_to_total=part.double().norm().item()/max(1e-30,tn),projection_on_total=dot(part,total)/max(1e-30,tn*tn))
        norm=tn
    else:
        norm=float(torch.nn.utils.clip_grad_norm_(list(params.values()),1,error_if_nonfinite=True))
        if step:opt.step()
    return dict(step=b['step'],terms=stats,loss=math.fsum(z['coef']*z['loss'] for z in stats),preclip_norm=norm,diag=diag,seconds=time.monotonic()-t)
def lineage():
    return dict(protocol=PIN,initial_adapter=init,schedule=objhash(blocks),greedy_replay=objhash(signed),active_masks=filehash(plan),kl_anchors=filehash(teacher/'index.json'))
def cursors(n):return dict(open_kl=sum(b['kl'][0]!='dialogue' for b in blocks[:n]),dialogue=sum(b['kl'][0]=='dialogue' for b in blocks[:n]))
class DeviceRNG:
    get_state=staticmethod(torch.cuda.get_rng_state)
    set_state=staticmethod(torch.cuda.set_rng_state)
def savecp(path,i):return commit(path,i,params,opt,DeviceRNG,lineage(),cursors(i))
def loadcp(path,i):return restore(path/f'{i:04d}',filehash(path/f'{i:04d}'/'commit.json'),lineage(),cursors(i),params,opt,DeviceRNG)
def state(i,row):
    np_state=np.random.get_state()
    return dict(params=sig(params.items()),optimizer=sig((n+'/'+k,t) for n,v in params.items() for k,t in opt.state[v].items() if torch.is_tensor(t)),loss=row['loss'],terms=row['terms'],preclip=row['preclip_norm'],rng=sig([('device',torch.cuda.get_rng_state()),('cpu',torch.get_rng_state())]),python_rng=objhash(random.getstate()),numpy_rng=objhash([np_state[0],np_state[1].tolist(),*np_state[2:]]),next_inputs=objhash(blocks[i]))
def kernelcheck():
    replay=[]
    with torch.no_grad():
        for pair in proof['replay']:
            old=[];new=[];directions=[]
            for k in pair['keys']:
                raw=load_file(rows[k]['rowfile'])['row'];live=project(score_input(k),1,score_key=k)[0].cpu()
                v=[utility(raw.float().numpy(),t) for t in (1,3)]
                w=[utility(live.float().numpy(),t) for t in (1,3)]
                old.append([a for a,z in v]);new.append([a for a,z in w])
                directions.append(dict(key=k,expected_binding=bindings[k],actual_binding_matched=True,dZ=abs(v[0][1]-w[0][1]),du=[abs(a[0]-b[0]) for a,b in zip(v,w)]))
            tests=[]
            for i,limit in enumerate(admission['limits']):
                g=old[0][i]-old[1][i];f=new[0][i]-new[1][i];outside=abs(g)>limit
                tests.append(dict(tau=[1,3][i],cache_gap=g,full_gap=f,outside=outside,flip=bool(np.sign(g)!=np.sign(f)),passed=not outside or bool(np.sign(g)==np.sign(f))))
            replay.append(dict(keys=pair['keys'],directions=directions,temperatures=tests))
    save(job/'numerical-replay.json',replay)
    if not all(all(d['dZ']<=.001 for d in v['directions']) and all(t['passed'] for t in v['temperatures']) for v in replay):
        return dict(route='STOP_D0_ZERO_FIT',reason='新数值门：带外排序翻转或原生 Z 超差')
    grad=[]
    for i in proof['gradient']:
        beat('gradient witness',step=i);r=update(blocks[i-1],False,True);grad.append(r);save(job/'gradients.json',grad)
    di=[r['diag'] for r in grad];cos=[r['cosine'] for r in di if r['cosine'] is not None]
    if not cos:return dict(route='STOP_D0_ZERO_FIT',reason='无共激活的双排序梯度')
    sat=[g for d in di for g in d['saturation']['grad_norms']]
    flags=gradient_review([d['ratio'] for d in di],cos,[d['clip'] for d in di],positive_bt=all(any(d['norms'][x]>0 for d in di) for x in ('human','program')),finite=True,sat_pairs=len(sat),sat_has_gradient=any(g>0 for g in sat))
    if any(flags.values()):return dict(route='STOP_D0_ZERO_FIT',reason='梯度复核线触发',flags=flags)
    r=update(blocks[0],True)
    existing=job/'0001'/'commit.json'
    if existing.is_file():loadcp(job,1)
    else:savecp(job,1)
    # Include longest active BT pair by largest side and by total pair length, plus all KL streams, with real optimizer states.
    outcomes=[]
    for stream in ('human','program'):
        t=[(s['keys'],s['winner_slot']) for b in blocks for v in b['program'] for s in [proof['pairs'][v]]] if stream=='program' else [([f"{h['position']:04d}-{j}" for j in (0,1)],h['winner_slot']) for b in blocks for h in b['human'] if h['active']]
        def leng(k):rec=rows[k];return arrays[rec['package']][0][k]['n']+rec['coords']['mark']
        for pool in (max,sum):
            keys,w=max(t,key=lambda p:pool(map(leng,p[0])));opt.zero_grad(set_to_none=True);term_pair(keys,w,1);outcomes.append([stream,keys,list(map(leng,keys))])
    for stream in sorted({s for s,k in anchors}):
        k=max((k for s,k in anchors if s==stream),key=lambda k:len(anch_input(stream,k)[0][0]));opt.zero_grad(set_to_none=True)
        self_kl(project(*anch_input(stream,k)),teach(stream,k)).backward();outcomes.append([stream,k,len(anch_input(stream,k)[0][0])])
    free,total=torch.cuda.mem_get_info();margin=total-torch.cuda.max_memory_reserved()
    save(job/'memory.json',dict(longest=outcomes,allocated=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved(),free=free,total=total,headroom=margin))
    if min(margin,free)<2**30:return dict(route='STOP_D0_ZERO_FIT',reason='最长样本显存余量低于 1 GiB',headroom=margin,free_bytes=free)
    # Restore the saved RNG state to the exact step-1 boundary; longest witnesses never updated weights.
    loadcp(job,1);two=update(blocks[1],True);save(job/'expected-next.json',state(2,two));return dict(route='KERNEL_PASS',median_ratio=float(np.median([d['ratio'] for d in di])),headroom=margin,next='cold restore')
def cold():
    assert loadcp(smoke,1)==2;two=update(blocks[1],True);got=state(2,two);expected=read(smoke/'expected-next.json')
    save(job/'observed.json',got);return dict(route='COLD_PASS' if got==expected else 'STOP_D0_ZERO_FIT',reason='' if got==expected else '冷恢复的下一步逐位不一致',comparison={k:got[k]==v for k,v in expected.items()})
def online(k):
    x,m=layout(k);n=len(x);pos=torch.arange(n+192,device='cuda');am=torch.tensor([m+[1]*192],device='cuda');cur=torch.tensor([x],device='cuda');kv=DynamicCache();ids=[];logged=[]
    with torch.no_grad(),torch.autocast('cuda',torch.bfloat16):
        for j in range(192):
            cp=pos[:n] if j==0 else pos[n+j-1:n+j]
            out=model(input_ids=cur,attention_mask=am[:,:n+j],position_ids=cp[None],cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
            kv=out.past_key_values;row=out.logits[0,-1];digit=int(row.argmax());cur=torch.tensor([[digit]],device='cuda')
            if 15<=digit<=20 and __import__('re').search(r'Score:\s*\Z',decode(ids)):logged.append(float(expected_score(row)))
            ids.append(digit)
            if digit in (151645,151643):break
        return dict(ids=ids,stop='EOS' if ids[-1] in (151645,151643) else 'CAP',online_u3=logged[0] if logged else None,updated_on_cached_u3=float(expected_score(project(score_input(k),1,score_key=k)[0])))
def fit_or_drift():
    official=kind=='fit';end=1277 if official else 64;folder=formal if official else job
    steps=folder/'steps';steps.mkdir(exist_ok=True)
    cp=folder/'checkpoints';cp.mkdir(exist_ok=True)
    done=sorted(int(p.name) for p in cp.iterdir() if p.name.isdigit() and (p/'commit.json').exists())
    start=loadcp(cp,done[-1]) if done else 1
    for i in range(start,end+1):
        beat('formal update' if official else 'disposable update',step=i,total=end)
        row=update(blocks[i-1],True);save(steps/f'{i:04d}.json',row)
        if i%64==0 or i==end:savecp(cp,i)
    if official:
        model.save_pretrained(formal/'terminal-adapter',safe_serialization=True,save_embedding_layers=False)
        return dict(route='MEASURE_ALL_THREE',step=1277,adapter=filehash(formal/'terminal-adapter/adapter_model.safetensors'),next='CLOSED, PUBLIC, POOL')
    model.eval();base={};live={}
    for pair in proof['drift']:
        for k in pair['keys']:
            beat('online drift',completed=len(live),total=64);base[k]=rows[k];live[k]=online(k)
    save(job/'online.json',live);result=measure(proof['drift'],base,live,decode,split);save(job/'drift.json',result)
    return dict(route=result['decision']['route'],metrics=result['metrics'],reasons=result['decision']['reasons'])
dispatch={'anchors':anchors_test,'kernelcheck':kernelcheck,'cold':cold,'drift':fit_or_drift,'fit':fit_or_drift}
try:
    result=dispatch[kind]()
except BadBinding as error:
    result=dict(route='STOP_D0_ZERO_FIT' if kind!='fit' else 'INCOMPLETE',reason='实际整句输入与封存前缀、mask 或 RoPE 绑定不符',key=str(error))
except torch.OutOfMemoryError:
    if kind!='kernelcheck':raise
    result=dict(route='STOP_D0_ZERO_FIT',reason='真实显存预检发生 CUDA OOM',peak=torch.cuda.max_memory_reserved())
save(job/'result.json',{**result,'protocol':PIN,'initial':init,'uuid':os.environ['CUDA_VISIBLE_DEVICES']})
