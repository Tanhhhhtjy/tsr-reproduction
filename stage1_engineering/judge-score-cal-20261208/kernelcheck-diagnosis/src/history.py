"""Recount comparable measurements solely from archived DirectVerifiable training witnesses."""
from data import load,write,sha,D,ENG
import numpy as np,torch
from safetensors.torch import load_file
torch.set_num_threads(1)
h=ENG/'judge-direct-verifiable-20261204/resume/run'
p=load(h/'inputs/program.json');pre=load(h/'checks/prefix-values.json')
seal=load(h/'checks/prefix-seal.json');repeats={}
for folder,receipt_hash in seal['receipts'].items():
    if not folder.startswith('r-'):continue
    k=folder[2:]
    rows=[]
    for sub in [folder,'u-'+k]:
        d=h/'raw/prefix'/sub
        assert sha(d/'receipt.json')==seal['receipts'][sub]
        rec=load(d/'receipt.json')
        assert sha(d/'logits.safetensors')==rec['logits_sha256']
        rows.append(load_file(str(d/'logits.safetensors'))['logits'])
    assert torch.equal(*rows)
    repeats[k]=float((rows[0].float()-rows[1].float()).abs().max())
assert len(repeats)==8
def get(row,t):
    a=row[15:21].double();return float(a.div(t).softmax(0)@torch.arange(6,dtype=torch.float64)),float(row.double().softmax(0)[15:21].sum())
res=[]; flips={1:0,3:0};wrong=0
for block in sorted((h/'smoke/steps-smoke').glob('w*')):
    r=load(block/'receipt.json');assert r['updated'] is False
    assert sha(block/'logits.safetensors')==r['raw_sha256']
    for term in r['terms']:
        if term['kind']!='program':continue
        s=load_file(str(block/'logits.safetensors'))
        group=[]
        for i,k in enumerate(term['keys']):
            d=h/'raw/prefix'/('u-'+k)
            assert sha(d/'receipt.json')==seal['receipts']['u-'+k]
            rec=load(d/'receipt.json')
            assert sha(d/'logits.safetensors')==rec['logits_sha256']
            pref=p[k]['prefix'];j=len(pref)
            assert pref==pre[k]['prefix']==rec['output_ids'][:j] and rec['output_ids'][j]==pre[k]['digit']+15
            raw=load_file(str(d/'logits.safetensors'))['logits'][j];live=s['program_'+str(i)]
            a,z=get(raw,1);b,y=get(live,1);c=get(raw,3)[0];e=get(live,3)[0]
            assert abs(a-pre[k]['u'])<1e-12 and abs(b-term['u'][i])<1e-12
            res.append(dict(block=block.name,key=k,mark=j,u_cache=[a,c],u_full=[b,e],du1=abs(a-b),du3=abs(c-e),dz=abs(z-y),six_max=float((raw.float()-live.float())[15:21].abs().max())))
            group.append(res[-1])
        for it,t in enumerate([1,3]):
            g=[np.sign(group[0][v][it]-group[1][v][it]) for v in ['u_cache','u_full']]
            flips[t]+=int(g[0]!=g[1])
anchor=load(h/'teacher/index.json')['rows']
assert all(a['equal'] and a['KL']==0 for a in anchor)
write(D/'checks/previous-run.json',dict(historical_prefix=load(h/'decisions/prefix.json'),online_repeat_maxfull=repeats,kl_anchor_equal=len(anchor),program_no_update_comparison=res,pair_sign_mismatch=flips,above_current_bands=sum(v['du1']>.02 or v['du3']>.02 or v['dz']>.001 for v in res),maxima={v:max(x[v] for x in res) for v in ['du1','du3','dz','six_max']}))
