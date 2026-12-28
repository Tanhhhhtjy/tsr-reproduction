"""Synthetic seven-term record with mirror consistency and independent recovery of scalar weights."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import copy
import fit_plan as sc,training_receipts as vr
from math import fsum
def tamper(block,logs,h,p):
    errors=Counter()
    def reject(tag,rows):
        try:vr.check_block(block,rows,p,h,100)
        except (ValueError,KeyError,AssertionError):errors[tag]+=1
        else:raise AssertionError(tag)
    for k,y in [('moment_bytes',0),('all_states_cuda',False),('stream_norm',[0]*5),
             ('gram',[0]*49),('clip_factor',2.),('ratio_5',0.)]:
        rows=copy.deepcopy(logs)
        for r in rows:r['stats'][k]=y
        reject(k,rows)
    for k in ('missing','duplicate','coefficient','wrong_digit','step','rank','uuid'):
        rows=copy.deepcopy(logs);r=rows[0];a=r['telemetry']['scalars']
        if k=='missing':a.pop()
        elif k=='duplicate':a.append(a[0])
        elif k=='coefficient':a[0][k]*=.5
        elif k=='wrong_digit':next(iter(r['telemetry']['utilities'].values()))[6]=1e9
        else:r[k]=None
        reject(k,rows)
    return errors
def test():
    hidden_cpu()
    import torch,joint
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    assert not torch.cuda.is_initialized()
    torch.manual_seed(145122)
    h={k:dict(winner=i%2,blind_input=429+i,pair_input=1841-i)for i,k in enumerate('abcd')}
    p={k:dict(winner=1-i%2)for i,k in enumerate('xyz')}
    row=dict(i=4,human=list(h),program=list(p),solve=['x'],focus='b',compare='a',compare_order=1,dialogue='q')
    row['weights']=list(map(float,sc.coefficients(row,100)))
    row['lane']=sc.placement(row,h,p,{})
    _,g=joint.compatibility(torch.randn((7,16384)))
    z=g.tolist()
    common=dict(component_norm=z[:7],stream_norm=z[7:12],ratio_5=z[12],ratio_6=z[13],ratio_7=z[14],
        combined=z[15],gram=z[16:],clip_norm=z[15],clip_factor=1./(z[15]+1e-6),moment_bytes=100664064,all_states_cuda=True)
    logs=[]
    for rank in [0,1]:
        utils={};members=[]
        def add(t,k,y):
            members.append(dict(term=t,event=k,raw=float(y),coefficient=row['weights'][sc.STREAMS.index(t)]))
        for t,k in row['lane'][rank]:
            if t in ('human','program'):
                u=joint.utility(torch.randn(4,32)*20.).reshape(2,2)
                y=(p if t=='program'else h)[k]['winner']
                loss,c=joint.pair_terms(u,y,t=='program')
                utils[k]=c.tolist()+u.flatten().tolist()
                add(t,k,loss.item())
                if t=='program':add('claim',k,.8)
            else:add(t,k,.05)
        logs.append(dict(step=4,signature=idh(row),uuid=UIDS[rank],lease='CPU-only',peak_reserved=9,peak_allocated=5,seconds=1,
                       stats=common,rank=rank,telemetry=dict(scalars=members,utilities=utils)))
    vals,relerr=vr.check_block(row,logs,p,h,100)
    assert len(vals)==14 and relerr<5.e-6
    errs=tamper(row,logs,h,p)
    assert len(errs)==13 and not torch.cuda.is_initialized()
    out=dict(synthetic=True,train_updates=0,gram_relative_error=relerr,rows=len(vals),negative_rejections=errs,
          hashes={t:hashfile(HERE_F/t) for t in ['check_receipts.py','fit_runtime.py','training_receipts.py','fit_plan.py']})
    write(CHECK/'training-receipts.json',out);print(compact(out))
if __name__=='__main__':test()
