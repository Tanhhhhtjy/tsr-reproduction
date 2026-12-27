from pathlib import Path
import sys,os,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def run(job):
    cache=P/'scratch'/'cpu';cache.mkdir(exist_ok=True,parents=True)
    for name in ('HF_HOME','XDG_CACHE_HOME','TMPDIR','TORCH_HOME'):os.environ[name]=str(cache)
    import torch
    import numpy as np
    from safetensors.torch import load_file
    from transformers import AutoTokenizer
    from audit import score_row
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    torch.set_num_threads(1);tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    plan=read(P/'plan.json');spec=plan['jobs'][job];pin=sha(P/'plan.json')
    leases=[read(f) for f in (P/'logs').glob('*-'+job+'.lease.json')];assert any(r.get('exit')==0 and r['end'] for r in leases)
    values={};checks=[];d=P/'receipts'/job
    assert len(list(d.glob('*.json')))==len(spec['requests'])==len(list(d.glob('*.safetensors')))
    bank={s:{r['key']:r for r in read(RUN/'packages'/s/'index.json')} for s in set(s for s,k,m in spec['requests'])}
    for split,k,mode in spec['requests']:
        pre=mode+'-'+k;rr=read(d/(pre+'.json'))
        assert rr['binding']==dict(plan=pin,adapter=plan['checkpoints'][str(spec['step'])]['adapter'],step=spec['step'],job=job,split=split,mode=mode,key=k,layout=bank[split][k]['layout'])
        path=d/(pre+'.safetensors');assert sha(path)==rr['tensor_sha']
        v=load_file(str(path))['logits'];ids=v.argmax(1).tolist();assert ids==rr['output_ids'] and v.shape==(len(ids),152064) and torch.isfinite(v).all()
        eos=ids[-1] in (151645,151643);assert not set(ids[:-1])&{151645,151643} and (eos or len(ids)==10) and rr['stop']==('EOS' if eos else 'CAP')
        value=score_row(tok,ids[:-1] if eos else ids,v)
        if mode=='unique':values[k]=value
        else:
            ref=RUN/'raw/terminal-held'/('u-'+k)/'logits.safetensors' if mode=='witness' else d/('unique-'+k+'.safetensors')
            assert torch.equal(v,load_file(str(ref))['logits']);checks.append(dict(key=k,mode=mode,tensor_identical=True))
    assert len(checks)==2
    seal(P/'verified'/(job+'.json'),dict(job=job,adapter=plan['checkpoints'][str(spec['step'])]['adapter'],values=values,checks=checks,valid=sum(v['u'] is not None for v in values.values()),n=len(values),min_Z=min(v['Z'] for v in values.values() if v['Z'] is not None)))
if __name__=='__main__':run(sys.argv[1])
