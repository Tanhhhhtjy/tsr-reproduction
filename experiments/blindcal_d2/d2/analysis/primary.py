"""Compute the frozen estimands after the last post-update receipt is sealed."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import math,statistics
import numpy as np
import jobs,metrics,native,layout,templates
def distribution(v):
    a=list(v)
    if not a:return dict(n=0)
    return dict(n=len(a),q=[float(x) for x in np.quantile(a,[0,.1,.5,.9,1])],mean=statistics.fmean(a))
def grads():
    p=D/'training'
    rows=[[read(p/'steps'/f'{i:02d}-{j}.json') for i in range(1,49)]for j in (0,1)]
    final=[read(p/f'done-{r}.json')for r in (0,1)];base=[read(p/f'start-{r}.json')for r in (0,1)]
    assert all(t['steps']==48 and t['discard']and t['final']==final[0]['final']!=t['init']==final[0]['init']for t in final)
    assert all(t['threads']==t['interop']==1 and t['all_params_cuda'] and t['all_inputs_cuda']for t in base)
    assert {t['num_parameters']for t in base}=={12582912}
    losses=defaultdict(list)
    ratios=[x['ratio_5']for x in rows[0]]
    for i,(a,b)in enumerate(zip(*rows),1):
        assert i==a['i']==b['i'] and a['signature']==b['signature']
        assert a['all_states_cuda'] and b['all_states_cuda']and a['moment_bytes']==b['moment_bytes']
        assert a['component_norm']==b['component_norm']and a['ratio_5']==b['ratio_5']
        for v in a['losses']+b['losses']:losses[v['component']].append(v['value'])
    stat=dict(ratio_median=statistics.median(ratios),finite=all(math.isfinite(z) for r in rows for t in r for z in t['component_norm']+t['stream_norm']+t['gram']+[t['combined']]),
       initial_kl=base[0]['initial_kl'],step_n=48,formal=0,rank_init=final[0]['init'],rank_final=final[0]['final'],peak_bytes=[v['peak']for v in final],
       wall=[v['elapsed']for v in final],losses={k:distribution(g)for k,g in losses.items()},
       stream_health={k:distribution(t[k]for t in rows[0])for k in ['ratio_5','ratio_6','ratio_7','combined','clip_factor','clip_norm','seconds','moment_bytes']},
       component_norms=[distribution(t['component_norm'][k]for t in rows[0])for k in range(7)],real_optimizer_steps=48,checkpoint_reused=False)
    return stat
def score():
    clear_devices();verify_pin()
    assert (D/'seals/postb.json').is_file()
    from safetensors import safe_open
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    ui=jobs.interface();cores=grads()
    data={};summary={}
    for st in STAGES:
        idx=read(D/'seals'/(st+'-index.json'));seal=read(D/'seals'/(st+'.json'))
        assert len(idx)==count(st)and hashfile(D/'seals'/(st+'-index.json'))==seal['index']
        zs=[];ds=[];missing=0
        for key,info in idx.items():
            meta=info['row'];ids=meta['ids']
            assert key not in data
            record=dict(st=st,batch=info['batch'],text=ui.decode(eosfree(ids)),stop=meta['stop'],length=len(ids))
            if st in (Q,T):
                record.update(block=layout.note(ui,ids))
            elif st in (C,V):
                record.update(claim=layout.take_claim(ui,ids))
            else:
                offsets=ui.coordinates('B',ids)
                marks=None
                if offsets:
                    path=D/'raw'/st/info['batch']/(key+'.safetensors')
                    marks=[]
                    with safe_open(path,framework='pt',device='cpu')as tensor:
                        z=tensor.get_slice('logits')
                        assert z.get_shape()==[len(ids),152064]
                        for j in offsets:
                            row=z[j:j+1,:][0].float().numpy()
                            ret=layout.entry(ids[j],row)
                            marks.append({**ret,'logits6':[float(i) for i in row[15:21]]})
                            zs.append(ret['Z']);ds.append(ret['digit'])
                else:missing+=1
                record.update(marks=marks,coords=offsets)
            data[key]=record
        summary[st]=dict(count=len(idx),length=distribution(len(x['row']['ids'])for x in idx.values()),
             stop=Counter(x['row']['stop']for x in idx.values()),invalid_marks=missing if st in (B,U) else None,Z=distribution(zs),digits=Counter(ds))
    assert len(data)==total_calls()
    assert not torch.cuda.is_initialized()
    result,byview,mixed=metrics.analyze(data,cores)
    out=D/'tables'
    for name,d in [('directions',data),('views',byview),('mixed',mixed),('gradients',cores),('metrics',result),('health',summary)]:
        write(out/(name+'.json'),d)
    print(compact(dict(gate_A=result['A'],gate_B=result['B'],route=result['route'],base=result['overall'],front=result['dual_front'],mixed=result['mixed'],gradient=cores['ratio_median'])))
if __name__=='__main__':score()
