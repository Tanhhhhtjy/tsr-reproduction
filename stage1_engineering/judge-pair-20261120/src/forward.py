"""Deterministic last-token readouts in both presentation orders, one prompt per forward."""
from hashlib import sha256
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import (FULL,MODEL,W,check,decide,digest,read,render,save,sha_text,token_input)

def free_device():
    query=['nvidia-smi','--query-gpu=index,uuid,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits']
    gpus=subprocess.check_output(query,text=True).splitlines()
    busy=set(subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid','--format=csv,noheader'],text=True).splitlines())
    available=[l.split(',')[1].strip() for l in gpus if l.split(',')[1].strip() not in busy and
               int(l.split(',')[2])<100 and int(l.split(',')[4])==0 and int(l.split(',')[3])>=30000]
    check(available,'no idle GPU')
    return available[0],gpus,sorted(busy)

def packed(path,vectors):
    import numpy as np
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.npz',delete=False) as f:
        tmp=Path(f.name)
        try:
            np.savez_compressed(f,**vectors);f.flush();os.fsync(f.fileno())
            try:os.link(tmp,path)
            except FileExistsError:check(digest(tmp)==digest(path),'logit content changed')
        finally:tmp.unlink(missing_ok=True)

def main():
    plan=read(W/'plan.json')
    check(plan['inputs_sha256']==digest(W/'inputs.json'),'plan pin')
    uuid,gpus,busy=free_device()
    os.environ.update(CUDA_VISIBLE_DEVICES=uuid,CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',HF_HOME=str(W/'local-cache'),
                      TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import torch, transformers
    check(torch.cuda.device_count()==1,'visible device')
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(42)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    start=time.time()
    env=dict(start_unix=start,host=socket.gethostname(),uuid=uuid,gpu_snapshot=gpus,occupied_compute_uuids=busy,
             torch=torch.__version__,transformers=transformers.__version__,cuda=torch.version.cuda,
             device=torch.cuda.get_device_name(0),seed=42,attention='eager',dtype='bfloat16',use_cache=False,
             code_sha256=digest(Path(__file__)),plan_sha256=digest(W/'plan.json'),argv=sys.argv,python=sys.executable)
    save(W/'logs'/f'gpu-{time.time_ns()}.json',env)
    tok=transformers.AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    model=transformers.AutoModelForCausalLM.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False,
                        torch_dtype=torch.bfloat16,attn_implementation='eager').eval().to('cuda:0')
    check(not model.training and next(model.parameters()).dtype==torch.bfloat16 and model.config._attn_implementation=='eager','model mode')
    def run(ids,labels):
        inputs=torch.tensor([ids],device='cuda:0')
        with torch.inference_mode():
            logits=model(input_ids=inputs,use_cache=False,num_logits_to_keep=1).logits[0,-1].float().cpu().contiguous()
        v=logits.double()
        lab=v[labels]
        mass=(lab.logsumexp(0)-v.logsumexp(0)).exp().item()
        prob=lab.softmax(0).tolist()
        arr=logits.numpy()
        check(np.isfinite(arr).all() and 0<mass<=1.0000000000001,'invalid vocabulary mass')
        return arr,dict(label_logits=lab.tolist(),prob=prob,Z=mass,logsumexp_vocab=float(v.logsumexp(0)),
                        full_logits_sha256=sha256(arr.tobytes()).hexdigest())
    full={r['row']:r for r in read(FULL)['rows']}
    count=0;calls=0
    for rec in plan['rows']:
        if rec['raw']==rec['lc']:continue
        rid=rec['row'];r=full[rid];cs=r['candidates'];i,j=rec['raw'],rec['lc']
        target=W/'readouts'/f'{rid}.json';path=W/'logits'/f'{rid}.npz'
        if target.exists():
            prior=read(target)
            check(prior['plan_sha256']==env['plan_sha256'] and prior['logits_file_sha256']==digest(path)
                  and prior['prompt_file_sha256']==digest(W/'prompts'/f'{rid}.json'),'resume artifact')
            continue
        vals={};records={};prompts={}
        for order,x,y in [('ab',i,j),('ba',j,i)]:
            prompt=render(tok,r['prompt'],cs[x]['text'],cs[y]['text'])
            ids,labels=token_input(tok,prompt)
            check(len(ids)<=model.config.max_position_embeddings,'context overflow')
            arr,obs=run(ids,labels);calls+=1
            again=None
            if rid in plan['repeat_rows']:
                second,again=run(ids,labels);calls+=1
                check(np.array_equal(second,arr) and again==obs,'non-reproducible forward')
            prompts[order]=prompt
            vals[order]=arr
            records[order]=dict(slot_A=cs[x]['id'],slot_B=cs[y]['id'],label_ids=labels,n_tokens=len(ids),
                                input_ids_sha256=sha256(np.asarray(ids,dtype='<i4').tobytes()).hexdigest(),
                                prompt_sha256=sha_text(prompt),repeat=again,**obs)
        pp=W/'prompts'/f'{rid}.json'
        save(pp,prompts)
        packed(path,vals)
        save(target,dict(row=rid,orders=records,plan_sha256=env['plan_sha256'],logits_file_sha256=digest(path),
                         prompt_file_sha256=digest(pp),**decide(records['ab'],records['ba'])))
        count+=1
        if count==1 or count%25==0:print('completed divergent pairs',count,'gpu',uuid,flush=True)
    save(W/'logs'/f'forward-finished-{time.time_ns()}.json',dict(start=start,end=time.time(),forwards=calls,completed_new=count,gpu=uuid))
    print('completed new pairs',count,'forwards',calls,flush=True)

if __name__=='__main__':
    main()
