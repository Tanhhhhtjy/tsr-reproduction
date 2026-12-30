"""Synthetic BF16 fixture for the live D5 comparison gate, using no model or panel."""
import sys,os,math,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import gates,jobs,layout,torch
from safetensors.torch import save as serialize
sys.path.insert(0,str(FIT/'v5/src'))
from audit_sampling import logits
from audit_io import readout
def main():
    clear_devices()
    ui=jobs.interface()
    with tempfile.TemporaryDirectory(dir=D/'checks') as tmp,patch.object(gates,'D',Path(tmp)):
        p=Path(tmp); idx={};gold={}
        for i,(text,valid,bad)in enumerate([('Short comparison.\nScore A: 5\nScore B: 1',True,False),
             ('Score A: 1\nScore B: 5',True,False),('Response A: 5\nScore B: 1',False,True),
             ('No scores',False,False)]):
            ids=ui.enc(text)+[151645];z=torch.zeros(len(ids),152064,dtype=torch.bfloat16)
            for j,k in enumerate(ids):z[j,k]=16.
            path=p/'raw'/B/'cpu'/(str(i)+'.safetensors')
            put(path,serialize({'logits':z}),True)
            mat=logits(path,hashfile(path),len(ids))
            val=readout(ui,ids,mat)
            assert val['valid']==valid
            gold[str(i)]=([x['u3']for x in val['scalar']]if valid else None,bad)
            idx[str(i)]=dict(batch='cpu',row={'ids':ids})
        write(p/'seals'/(B+'-index.json'),idx)
        got=gates.raw_pair(ui,B)
        for k,(vec,bad)in got.items():
            assert bad==gold[k][1]
            if vec is None:assert gold[k][0]is None
            else:assert all(abs(x-y)<2e-13 for x,y in zip(vec,gold[k][0],strict=True))
        pairs={str(j):dict(winner=j%2)for j in range(48)}
        raw={jobs.bid(k,'human',j,B):got[str(j^r['winner'])]for k,r in pairs.items()for j in (0,1)}
        v,_=gates.summarize_people(pairs,raw,B)
        assert v['valid']==96 and v['correct']==48 and v['mean_abs_bias']==0.0
        for k in ['0','1']:raw[jobs.bid(k,'human',0,B)]=got['3']
        v2,_=gates.summarize_people(pairs,raw,B)
        assert v2['valid']==94 and v2['correct']==46 and abs(v2['mean_abs_delta']-v['mean_abs_delta']*46/48)<1e-12
        assert all(gates.human_limits(v2).values())and not all(gates.human_limits(v2,v).values())
        raw[jobs.bid('0','human',0,B)]=got['2']
        assert not all(gates.human_limits(gates.summarize_people(pairs,raw,B)[0]).values())
        assert not torch.cuda.is_initialized()
    proof=dict(synthetic_only=True,full_bf16=True,independent_rows=4,complete=48,partial=46,invalid_no_reweight=True,reject_bad_marker=True,real_inference=0)
    write(D/'checks/ledger-fixture.json',proof)
    print(compact(proof))
if __name__=='__main__':main()
