"""Independent CPU sums, package validation and before/after bindings for the postmortem."""
from pathlib import Path
import sys,math,os,re
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
cache=P/'scratch'/'cpu';cache.mkdir(exist_ok=True,parents=True)
for envkey in ('HF_HOME','TMPDIR','XDG_CACHE_HOME','TORCH_HOME'):os.environ[envkey]=str(cache)
import numpy as np
from scipy.special import logsumexp
from safetensors.torch import load_file
from transformers import AutoTokenizer
import torch
def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    torch.set_num_threads(1);tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    plan=read(P/'plan.json');pin=sha(P/'plan.json')
    original=read(RUN/'verification/delivery.json')
    assert all(sha(RUN/n)==h for n,h in original['sha256'].items())
    snap=read(S/'resume/checks/formal-before.json')
    assert {str(f.relative_to(S/'formal')):sha(f) for f in (S/'formal').rglob('*') if f.is_file()}==snap
    for st,info in plan['checkpoints'].items():
        cp=RUN/f'checkpoints/{int(st):04}';assert sha(cp/'commit.json')==info['commit'] and sha(cp/'adapter/adapter_model.safetensors')==info['adapter']
    phasevals={};binding={};details={}
    for j,job in plan['jobs'].items():
        vals={};f=P/'verified'/(j+'.json');primary=read(f)['values'];binding[j]=sha(f)
        for split,key,mode in job['requests']:
            if mode!='unique':continue
            d=P/'receipts'/j;rc=read(d/('unique-'+key+'.json'));tensor=d/('unique-'+key+'.safetensors')
            assert rc['binding']['plan']==pin and rc['binding']['adapter']==plan['checkpoints'][str(job['step'])]['adapter'] and sha(tensor)==rc['tensor_sha']
            logits=load_file(str(tensor))['logits'];ids=logits.argmax(1).tolist()
            assert ids==rc['output_ids']
            decode=lambda a:tok.decode(a,skip_special_tokens=False,clean_up_tokenization_spaces=False)
            body=decode(ids[:-1] if ids[-1] in (151643,151645) else ids)
            m=re.search(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))',body);v=primary[key]
            if m is None:assert v['u'] is None;vals[key]=None;continue
            k=next(i for i,digit in enumerate(ids) if digit==15+int(m[1]) and decode(ids[:i])==body[:m.start(1)])
            a=logits[k].double().numpy();ls=logsumexp(a[15:21]);u=float(np.exp(a[15:21]-ls)@np.arange(6));z=float(np.exp(ls-logsumexp(a)))
            assert abs(u-v['u'])<1e-12 and abs(z-v['Z'])<1e-12
            vals[key]=u
        phasevals.setdefault((job['step'],'held' if j.startswith('path') else 'train'),{}).update(vals)
    for (st,split),vals in phasevals.items():
        pp=read(S/f'private/{split}-pairs.json')
        sub=[r for r in pp if r['keys'][0] in vals]
        assert {k for r in sub for k in r['keys']}==set(vals)
        cnt=Counter();right=0;tie=0
        for r in sub:
            u,v=[vals[k] for k in r['keys']]
            if u is None or v is None or u==v:tie+=1;ok=False
            else:ok=int(v>u)==r['winner_slot']
            cnt[r['source']]+=int(ok);right+=int(ok)
        rec=dict(sources=len(cnt),both=sum(n==2 for n in cnt.values()),views=len(sub),correct=right,tie_or_missing=tie)
        tar=read(P/'train-performance.json')['terminal']['all'] if split=='train' else read(P/'trajectory.json')['step_stats'][str(st)]['all']
        assert all(tar[k]==v for k,v in rec.items());details[str(st)]=rec
    book=[read(f) for f in sorted((P/'logs').glob('*.lease.json'))];assert all(r['end'] for r in book)
    out=dict(status='VERIFIED',plan_sha256=pin,checkpoints=plan['checkpoints'],original_delivery_sha256=sha(RUN/'verification/delivery.json'),original_formal_files=len(snap),old_route=read(RUN/'route.json')['route'],completed_unique=sum(len(v) for v in phasevals.values()),technical_controls=sum(len(read(P/'verified'/(j+'.json'))['checks']) for j in plan['jobs']),independent_counts=details,verified_package_hashes=binding,gpu_seconds=sum(r['seconds'] for r in book),leases=[{k:r.get(k) for k in ('job','uuid','seconds','exit','error','start','end')} for r in book],no_gradient_updates=True,api_calls=0)
    write(P/'verification.json',out)
if __name__=='__main__':main()
