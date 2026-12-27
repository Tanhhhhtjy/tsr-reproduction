"""One read of M1. No other weights, training, online services or labels."""
import os,sys,time,subprocess,gc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from spans import load_spans
from rules import first,choose,citation
import numpy as np

def main():
    start=time.time()
    doc=protocol();assert sys.argv[1]=='read' and not receipt('read').exists()
    gpu=os.environ['CUDA_VISIBLE_DEVICES'];assert int(os.environ['LEASE_PID'])==os.getppid() and re.fullmatch(r'GPU-[\da-f-]{36}',gpu)
    assert read(R/'checks/preflight.json')['passed']
    for path,(sha,n,t) in read(R/'checks/assets.json')['files'].items():
        z=P/path;assert z.parent==M and (n,t)==(z.stat().st_size,z.stat().st_mtime_ns)
    import torch,transformers,pynvml
    from transformers import AutoModelForCausalLM,DynamicCache
    torch.set_grad_enabled(False);torch.manual_seed(42)
    pynvml.nvmlInit()
    try:
        device=pynvml.nvmlDeviceGetHandleByUUID(gpu)
        assert pynvml.nvmlDeviceGetUUID(device)==gpu
    finally:pynvml.nvmlShutdown()
    assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0)
    assert f'transformers {transformers.__version__} torch {torch.__version__} bf16 sdpa'==doc['engine']
    net=AutoModelForCausalLM.from_pretrained(M,torch_dtype=torch.bfloat16,local_files_only=True,trust_remote_code=False,attn_implementation='sdpa',use_safetensors=True).requires_grad_(False).eval().to('cuda:0')
    assert not net.training and all(not p.requires_grad for p in net.parameters())
    loaded=time.time();print('LOADED',gpu,loaded-start,flush=True)
    design=read(R/'inputs/design.json')
    idx=read(R/'inputs/index.json')
    @torch.inference_mode()
    def batch(arm,rows,indices):
        w=[rows[i] for i in indices]
        k=max(len(t['ids']) for t in w)
        parts=[0]*len(w)
        cache=DynamicCache()
        def get(ids,mask):
            source=torch.tensor(ids,device='cuda',dtype=torch.long)
            pos=(mask.cumsum(dim=1)-1).clamp_min(0)[:,-source.shape[1]:]
            out=net.model(input_ids=source,attention_mask=mask,position_ids=pos,use_cache=True,past_key_values=cache,return_dict=True)
            assert out.past_key_values is cache
            logits=net.lm_head(out.last_hidden_state[:,-1,:])
            assert logits.dtype==torch.bfloat16 and bool(torch.isfinite(logits).all())
            return logits.contiguous().view(torch.uint16).cpu().numpy()
        left=[k-len(x['ids']) for x in w]
        tokens=[[0]*pad+x['ids'] for pad,x in zip(left,w)]
        mask=(torch.arange(k,device='cuda')[None,:]>=torch.tensor(left,device='cuda')[:,None]).long()
        vals=get(tokens,mask)
        saved=[[v.copy()] for v in vals]
        data=[];states={}
        for b,(j,z) in enumerate(zip(indices,w)):
            r=first(vals[b],design['codes'])
            r.update(id=z['id'],index=j,sha=z['chat_hash'],batch=int(k),left=left[b],steps=[])
            data.append(r)
            if r['state']=='Y':
                lib=load_spans(arm,j,idx[arm][j])
                states[b]=(lib,np.arange(len(lib)))
        advance=[[r['first']]+design['append'] if b in states else [0,0,0] for b,r in enumerate(data)]
        for step in range(25):
            if not states:break
            mask=torch.cat((mask,torch.ones((len(w),len(advance[0])),dtype=torch.long,device='cuda')),1)
            vals=get(advance,mask)
            advance=[[0] for b in w]
            for b in sorted(list(states)):
                l,active=states[b];r=data[b]
                saved[b].append(vals[b].copy())
                rec,remaining=choose(vals[b],l,active,step)
                r['steps'].append(rec);pick=rec['picked']
                if pick==1:
                    r['citation']=citation(l,remaining[0],w[b]['a'],w[b]['q'])
                    del states[b]
                else:
                    advance[b][0]=pick;states[b]=(l,remaining)
        assert not states
        return data,[np.stack(s) for s in saved]
    results={};proof=[]
    for arm in A:
        if arm=='development':
            if not read(R/'checks/instrument.json')['passed']:break
        tasks=read(R/'inputs'/(arm+'.json'))
        assert len(tasks)==doc['n'][arm] and not receipt(arm).exists()
        ordinal=sorted(range(len(tasks)),key=lambda i:(len(tasks[i]['ids']),tasks[i]['id']))
        blocks=[]
        if arm=='instrument':
            blocks=[ordinal[:2]];ordinal=ordinal[2:]
        blocks.extend(ordinal[i:i+doc['batch']] for i in range(0,len(ordinal),doc['batch']))
        begin=time.time();n=0;out=[]
        for j,indices in enumerate(blocks):
            assert int(os.environ['LEASE_PID'])==os.getppid()
            if any((R/'raw'/f'{arm}-{x:03d}.npy').exists() for x in indices):raise ValueError('sealed input in block')
            rows,values=batch(arm,tasks,indices)
            if j==0 and arm=='instrument':
                a2,v2=batch(arm,tasks,indices)
                assert rows==a2 and len(a2)==2 and all(np.array_equal(a,b) for a,b in zip(values,v2))
                proof=[dict(index=ii,rows=len(logits),kind='first and all quote rows',digest=digest(logits.tobytes())) for ii,logits in zip(indices,v2)]
                write(R/'checks/witness.json',dict(rows=proof,identical=True,seed=42))
                print('WITNESS',len(proof),'PASS',flush=True)
            for r,z in zip(rows,values):
                p=R/'raw'/('{}-{:03d}.npy'.format(arm,r['index']))
                with p.open('xb') as f:np.save(f,z,allow_pickle=False)
                r.update(raw=p.name,stored_rows=len(z),raw_sha=hfile(p))
            n+=len(indices);out.extend(rows)
            write(R/'run/counter.json',dict(phase=arm,n=n,total=len(tasks),utc=utc(),elapsed=time.time()-begin),False)
            print(arm,n,len(tasks),round(time.time()-begin,2),flush=True)
        assert n==len(tasks)
        write(receipt(arm),dict(arm=arm,n=n,lease=os.environ['RUN_LEASE'],uuid=gpu,seconds=time.time()-begin,at=utc(),protocol=hfile(R/'protocol.json'),
             inputs=hfile(R/'inputs'/(arm+'.json')),blocks=blocks,rows=sorted(out,key=lambda v:v['index'])))
        results[arm]=hfile(receipt(arm))
        write(R/'checks'/(arm+'-seal.json'),dict(arm=arm,receipt=results[arm],time=utc(),raw_hashes={z['id']:z['raw_sha'] for z in out}))
        if arm=='instrument':
            subprocess.run([str(PY),'-IBu',str(R/'src/check_controls.py')],check=True,env={**os.environ,'CUDA_VISIBLE_DEVICES':''})
    assert int(os.environ['LEASE_PID'])==os.getppid()
    write(receipt('read'),dict(arm='read',n=len(results),rows=[dict(stage=x,receipt=y) for x,y in results.items()],load=loaded-start,elapsed=time.time()-start,lease=os.environ['RUN_LEASE'],uuid=gpu,peak=int(torch.cuda.max_memory_allocated()),reserved=int(torch.cuda.max_memory_reserved()),witnesses=proof,protocol=hfile(R/'protocol.json'),total_ratings=sum(doc['n'][x] for x in results),training=0,api=0))
if __name__=='__main__':main()
