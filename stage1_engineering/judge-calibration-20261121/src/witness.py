import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import os
import random
import socket
import statistics
import subprocess
import time

def main():
    import j1
    check_pins()
    prov=read(S1/'formal/j1/provenance.json')
    assert prov['weights']==j1.checkpoint(MODEL) and prov['j1_source']==filehash(Path(j1.__file__))
    slots=[];lookup={}
    for row in read(S1H)['rows']:
        rid=row['row']
        j=read(S1/f'formal/j1/{rid}.json')
        assert j['pin']==PINS[S1H] and j['row']==rid
        for slot,c in zip(j['entries'],row['candidates'],strict=True):
            assert slot['id']==c['id']
            key=(rid,c['id'])
            lookup[key]=(row['prompt'],c['text'],slot)
            slots.append((slot['n_tokens'],key))
    bins=[[v for v in sorted(slots) if bucket(v[0])==b] for b in range(4)]
    rng=random.Random(20261121)
    # Four genuine candidates in each populated bin, covering both extremes.
    timed=[(b,v) for b,vs in enumerate(bins) if vs for v in sorted(set([vs[0],vs[-1]]+rng.sample(vs,min(2,len(vs)))))]
    r0=next(r for r in read(S1H)['rows'] if len({c['text'] for c in r['candidates']})>=3)
    seen=set(); fixture=[]
    for c in r0['candidates']:
        if c['text'] not in seen: fixture.append((r0['row'],c['id']));seen.add(c['text'])
        if len(fixture)==3:break
    snap=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits'],text=True).splitlines()
    busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid','--format=csv,noheader'],text=True).splitlines()
    cards=[a for line in snap if 'A800' in (a:=[s.strip() for s in line.split(',')])[0] and a[1] not in busy and int(a[2])<100 and int(a[4])==0 and int(a[3])>=40000]
    if not cards: raise RuntimeError('no idle 40GB A800: '+repr((snap,busy)))
    uuid=cards[0][1]
    os.environ.update(CUDA_VISIBLE_DEVICES=uuid,CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',HF_HOME=str(OUT/'local-cache'),TRITON_CACHE_DIR=str(OUT/'local-cache/triton'),CUDA_CACHE_PATH=str(OUT/'local-cache/cuda'),TORCH_HOME=str(OUT/'local-cache/torch'))
    import torch,transformers
    torch.manual_seed(42);torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    assert torch.cuda.device_count()==1
    start=time.time()
    env=dict(start=start,host=socket.gethostname(),uuid=uuid,snapshot=snap,busy=busy,torch=torch.__version__,transformers=transformers.__version__,cuda=torch.version.cuda,weights=prov['weights'],python=sys.executable,seed=42,deterministic=True,attention='eager',dtype='bfloat16')
    save('logs/gpu.json',env)
    tok=transformers.AutoTokenizer.from_pretrained(MODEL,local_files_only=True)
    m=transformers.AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,attn_implementation='eager',local_files_only=True).eval().requires_grad_(False).to('cuda')
    torch.cuda.synchronize()
    load=time.time()-start
    def tokens(k):
        q,a,s=lookup[k]
        text=j1.prompt_text(tok,q,a)
        assert text.endswith('Score: ') and digest(text)==s['prompt_sha256']
        ids,digits=j1.input_ids(tok,text)
        assert digits==s['digit_ids']==[16,17,18,19,20] and len(ids)==s['n_tokens']
        return ids
    def hidden(keys):
        rows=[tokens(k) for k in keys];n=max(map(len,rows))
        ids=torch.tensor([r+[tok.eos_token_id]*(n-len(r)) for r in rows],device='cuda')
        idx=torch.tensor([len(r)-1 for r in rows],device='cuda')
        mask=torch.arange(n,device='cuda')[None,:]<=idx[:,None]
        h=m.model(input_ids=ids,attention_mask=mask.long() if len(rows)>1 else None,use_cache=False).last_hidden_state
        return h[torch.arange(len(rows),device='cuda'),idx].contiguous()
    def unit(x):return torch.nn.functional.normalize(x.double(),dim=-1)
    # Arithmetic fixture, never trained or used for selection.
    w=torch.linspace(-1.,1.,4096,dtype=torch.float64)
    def score(x):return float(torch.dot(unit(x).cpu(),w))
    def fingerprint(x):return hashlib.sha256(x.cpu().contiguous().view(torch.uint8).numpy().tobytes()).hexdigest()
    timings=[];proj=[];mat=[]
    with torch.inference_mode():
        for k in fixture:
            ids=torch.tensor([tokens(k)],device='cuda')
            native=m(input_ids=ids,use_cache=False,output_hidden_states=True)
            h=native.hidden_states[-1]
            h1=hidden([k])[0]
            assert h1.shape==(4096,) and torch.equal(h[0,-1],h1) and torch.equal(hidden([k])[0],h1)
            projected=m.lm_head(h)[0,-1].float()
            ref=native.logits[0,-1].float()
            assert torch.equal(projected,ref)
            values=j1.read_logits(ref,[16,17,18,19,20])
            old=lookup[k][2]
            assert all(values[name]==old[name] for name in values)
            proj.append(dict(slot=k,n=ids.shape[1],index=ids.shape[1]-1,original_last_id=ids[0,-1].item(),norm=float(h1.double().norm()),unit_norm=float(unit(h1).norm()),hidden_sha=fingerprint(h1),full_vocab_equal=True,native_J1_values_equal=True,five_logits=ref[16:21].tolist(),fixture_utility=score(h1)))
            mat.append(h1.clone())
        del native,h,projected,ref
        many=hidden(fixture)
        assert torch.equal(many,hidden(fixture))
        mixed=[dict(bitwise=torch.equal(x,y),max_abs_diff=float((x.float()-y.float()).abs().max()),cosine=float(torch.dot(unit(x),unit(y)))) for x,y in zip(many,mat)]
        def utilities(keys):return {k:score(hidden([k])[0]) for k in keys}
        original=utilities(fixture)
        reversed_pool=utilities(fixture[::-1])
        assert original==reversed_pool
        u=list(original.values())
        duplicate=score(hidden([fixture[0]])[0])
        assert duplicate-u[0]==0 and all(a-b==-(b-a) for a in u for b in u)
        rank=lambda d:sorted(d,key=lambda k:(-d[k],fixture.index(k)))
        assert rank(original)==rank(reversed_pool) and all(not(a>b and b>c) or a>c for a in u for b in u for c in u)
        for b,(n,k) in timed:
            hidden([k]);torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats()
            ts=[]
            for _ in range(3):
                t=time.perf_counter();x=unit(hidden([k]));x.cpu();torch.cuda.synchronize();ts.append(time.perf_counter()-t)
            timings.append(dict(bin=b,slot=k,n=n,secs=ts,peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved()))
    stats={str(b):dict(n_candidates=sum(x['bin']==b for x in timings),timed_calls=len(t),min_seconds=min(t),median_seconds=statistics.median(t),max_seconds=max(t),tokens_per_second=sum(x['n']*len(x['secs']) for x in timings if x['bin']==b)/sum(t)) for b in range(4) if (t:=[v for x in timings if x['bin']==b for v in x['secs']])}
    save('smoke/witness.json',dict(passed=True,layout='last nonpadding token of J1 Score: suffix; post-final RMSNorm before lm_head, FP64 L2',projection=proj,padded_batch=mixed,padded_repeat_exact=True,canonical_microbatch=1,single_dispatch_order_exact=True,duplicate_zero=True,swap_sign=True,transitive=True,tie_order='original slot',frozen=True,fixture_description='linear ramp for arithmetic checks only',unique_timed_slots=len(timed),bins=stats,timings=timings,load_seconds=load,end_unix=time.time(),env_sha=filehash(OUT/'logs/gpu.json')))
    print('PASS one GPU',uuid,stats,flush=True)
if __name__=='__main__':main()
