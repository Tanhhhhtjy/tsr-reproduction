"""Reproduce both historic CPU formulas on the same pinned natural digit row."""
from data import D,ENG,load,write,sha
import sys,numpy as np,torch
from safetensors import safe_open
from concurrent.futures import ThreadPoolExecutor
h=ENG/'judge-direct-verifiable-20261204/resume/run'
sys.path.insert(0,str(ENG/'judge-qwen-self-20261130/src'))
from design import distribution
torch.set_num_threads(1)
seal=load(h/'checks/prefix-seal.json')
values=load(h/'checks/prefix-values.json')
assert sha(h/'checks/prefix-values.json')==seal['values']
def check(k):
    d=h/'raw/prefix'/('u-'+k);rc=load(d/'receipt.json');s=values[k];j=len(s['prefix'])
    assert sha(d/'receipt.json')==seal['receipts']['u-'+k] and rc['output_ids'][:j]==s['prefix'] and rc['output_ids'][j]==15+s['digit']
    f=d/'logits.safetensors';assert sha(f)==rc['logits_sha256']
    with safe_open(str(f),framework='pt') as sf:row=sf.get_slice('logits')[j:j+1][0].double().numpy()
    w=np.exp(row[15:21]-max(row[15:21]));u=float(w.dot(np.arange(6))/w.sum())
    z=float(np.exp(row[15:21]-max(row)).sum()/np.exp(row-max(row)).sum())
    assert u==s['u'] and z==s['Z']
    u2,z2,_=distribution(row)
    return [abs(u2-u),abs(z2-z)]
with ThreadPoolExecutor(max_workers=6) as pool:out=list(pool.map(check,values))
write(D/'checks/previous-same-row.json',dict(n=len(out),max_du=max(a[0] for a in out),max_dz=max(a[1] for a in out),tolerance_strict=1e-12,cache_values_exact_recount=True))
