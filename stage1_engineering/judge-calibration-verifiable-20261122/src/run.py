"""One idle A800, one bounded Stage-0 pass. No RPC, fitting, full-data entry or 4o inputs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
import socket,threading
sys.path.insert(0,str(S1))
import j1

def verify_inputs():
    plan=read(W/'plan.json');assert plan['protocol']==filehash(PR)==PINS[PR]
    assert all(filehash(p)==h for p,h in plan['source_hashes'].items())
    lock=read(W/'execution-lock.json')
    assert lock['plan']==filehash(W/'plan.json')
    for f,h in lock['sources'].items():assert filehash(W/'src'/f)==h,f
    return plan
def bind():
    uid=device()
    if not uid:print('BLOCKED_NO_IDLE_A800',flush=True);sys.exit(75)
    os.environ['CUDA_VISIBLE_DEVICES']=uid;cache_env()
    return uid

def witness(uid):
    import torch,transformers
    assert torch.cuda.device_count()==1
    torch.manual_seed(42);torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False
    start=time.time();ref=read(S1/'formal/j1/provenance.json')
    assert j1.checkpoint(M)==ref['weights']
    assert ref['j1_source']==filehash(Path(j1.__file__))
    # Recheck after hashing, before reserving device memory.
    if device()!=uid:raise SystemExit(75)
    tok=transformers.AutoTokenizer.from_pretrained(M,local_files_only=True)
    m=transformers.AutoModelForCausalLM.from_pretrained(M,local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='eager').eval().requires_grad_(False).to('cuda')
    archived=read(ROOT/'engineering/judge-calibration-20261121/smoke/witness.json')
    rmap={r['row']:r for r in read(H)['rows']};res=[];U=[]
    # Frozen, non-fitted arithmetic fixture.
    direction=torch.linspace(-1.,1.,4096,dtype=torch.float64)
    with torch.inference_mode():
        for old in archived['projection']:
            rid,slot=old['slot'];r=rmap[rid];c=next(c for c in r['candidates'] if c['id']==slot)
            txt=j1.prompt_text(tok,r['prompt'],c['text']);ids,d=j1.input_ids(tok,txt)
            j=next(e for e in read(S1/f'formal/j1/{rid}.json')['entries'] if e['id']==slot)
            assert sha(txt)==j['prompt_sha256'] and d==j['digit_ids']
            X=torch.tensor([ids],device='cuda')
            o=m(input_ids=X,use_cache=False,output_hidden_states=True)
            h=o.hidden_states[-1];last=h[0,-1];y=o.logits[0,-1].float()
            assert torch.equal(y,m.lm_head(h)[0,-1].float()) and y[d].tolist()==old['five_logits']
            assert all(j[k]==v for k,v in j1.read_logits(y,d).items())
            again=m.model(input_ids=X,use_cache=False).last_hidden_state[0,-1]
            assert torch.equal(again,last) and last.shape==(4096,)
            fp=hashlib.sha256(last.cpu().contiguous().view(torch.uint8).numpy().tobytes()).hexdigest()
            assert fp==old['hidden_sha']
            u=lambda a:float(torch.dot(torch.nn.functional.normalize(a.double(),dim=-1).cpu(),direction))
            assert u(last)==u(again)==old['fixture_utility']
            U.append(u(last));res.append(dict(row=rid,slot=slot,input_sha=sha(txt),five_logits=y[d].tolist(),hidden_sha=fp,fixture_u=U[-1],repeat=True,full_vocab_projection_exact=True,archive_five_logits_exact=True))
        assert all(a-b==-(b-a) for a in U for b in U)
    save('witness.json',dict(uuid=uid,model=M.as_posix(),weight_hashes=ref['weights'],archive=filehash(ROOT/'engineering/judge-calibration-20261121/smoke/witness.json'),passed=True,items=res,antisymmetry=True,torch=torch.__version__,transformers=transformers.__version__,batch=1,peak_bytes=torch.cuda.max_memory_allocated(),seconds=time.time()-start))
def generate(uid,plan):
    import pynvml
    pynvml.nvmlInit();handle=pynvml.nvmlDeviceGetHandleByUUID(uid)
    from vllm.platforms import cuda
    cuda.device_id_to_physical_device_id=lambda logical=0:pynvml.nvmlDeviceGetIndex(handle) if logical==0 else (_ for _ in ()).throw(ValueError('single GPU'))
    import vllm
    from transformers import AutoTokenizer
    assert read(W/'witness.json')['passed'] and filehash(PR)==PINS[PR]
    engine_start=time.time()
    tok=AutoTokenizer.from_pretrained(M,local_files_only=True)
    requests={}
    for r in plan['rows']:
        tasks=[]
        for k in range(8):
            f=r['family']
            mode='math' if f in ('A','MATH') else ('augmented' if k<4 else 'original')
            text=(r['orig']+'\n\n'+plan['decode']['math_suffix']) if mode=='math' else r['aug'] if mode=='augmented' else r['orig']
            prompt=tok.apply_chat_template(j1.CHAT(None,text,'chat'),tokenize=False,add_generation_prompt=True)
            seed=int(sha('20261122:'+r['id']+':'+str(k))[:8],16)%2147483647
            tasks.append((k,mode,prompt,seed))
        requests[r['id']]=tasks
    if device()!=uid:raise SystemExit(75)
    llm=vllm.LLM(model=str(M),tensor_parallel_size=1,dtype='bfloat16',trust_remote_code=False,seed=20261122,gpu_memory_utilization=.76,max_model_len=4096,max_num_seqs=64,enforce_eager=True,disable_log_stats=True)
    load=time.time()-engine_start
    sampling=plan['decode'];by_family={};begin=time.time()
    for family in ('A','B','MATH','V'):
        rows=[r for r in plan['rows'] if r['family']==family];todo=[]
        for r in rows:
            for k,mode,prompt,seed in requests[r['id']]:
                if len(tok.encode(prompt))+sampling['max_tokens']>4096:raise ValueError('input too long')
                path=W/'generations'/f"{r['id']}-{k}.json"
                if path.exists():
                    d=read(path);assert d['seed']==seed and d['prompt_sha256']==sha(prompt) and d['lock']==filehash(W/'execution-lock.json');continue
                todo.append((r,k,mode,prompt,seed))
        if not todo:continue
        params=[vllm.SamplingParams(n=1,temperature=sampling['temperature'],top_p=sampling['top_p'],top_k=-1,max_tokens=sampling['max_tokens'],stop=[tok.eos_token],seed=t[4]) for t in todo]
        peak=[pynvml.nvmlDeviceGetMemoryInfo(handle).used];done=threading.Event()
        def monitor():
            while not done.wait(.15):peak.append(pynvml.nvmlDeviceGetMemoryInfo(handle).used)
        mon=threading.Thread(target=monitor);mon.start();t0=time.time()
        try:out=llm.generate([t[3] for t in todo],params,use_tqdm=False)
        finally:done.set();mon.join()
        wall=time.time()-t0;ntok=0;ni=0
        for (r,k,mode,prompt,seed),obs in zip(todo,out,strict=True):
            assert obs.prompt==prompt and len(obs.outputs)==1
            cand=obs.outputs[0];ntok+=len(cand.token_ids);ni+=len(obs.prompt_token_ids)
            save('generations/'+f"{r['id']}-{k}.json",dict(id=r['id'],k=k,mode=mode,prompt=prompt,prompt_sha256=sha(prompt),seed=seed,text=cand.text,token_ids=list(cand.token_ids),n_tokens=len(cand.token_ids),input_tokens=len(obs.prompt_token_ids),finish_reason=cand.finish_reason,stop_reason=cand.stop_reason,lock=filehash(W/'execution-lock.json')))
        obs=dict(family=family,trajectories=len(todo),output_tokens=ntok,input_tokens=ni,wall_seconds=wall,tokens_per_second=ntok/wall,peak_device_bytes=max(peak),load_seconds=load,uuid=uid,vllm=vllm.__version__)
        save(f'logs/timing-{family}-{time.time_ns()}.json',obs);by_family[family]=obs
        print('completed',obs,flush=True)
    assert len(list((W/'generations').glob('*.json')))==384
    save('generation-complete.json',dict(lock=filehash(W/'execution-lock.json'),utc_end=time.time(),n=384,seconds_this_invocation=time.time()-begin,uuid=uid,load_seconds=load))
if __name__=='__main__':
    assert sys.flags.isolated and sys.flags.dont_write_bytecode
    plan=verify_inputs()
    if sys.argv[1]=='witness':witness(bind())
    elif sys.argv[1]=='generate':generate(bind(),plan)
    else:raise ValueError('only Stage-0 witness/generate')
