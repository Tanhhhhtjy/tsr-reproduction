"""Final-checkpoint-only readouts, with a single guarded load of HH400 after development."""
import sys,time,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
stage=sys.argv[1]
assert stage in ('stage1','stage2')
guard(stage)
import numpy as np
import torch
from peft import PeftModel
from safetensors.torch import load_file,save_file
from runtime import base
from validation import boot_paired
import j1

def cohort():
    if stage=='stage2':
        assert load(OUT/'formal/stage1.json')['passed']
        p=Path(P['frozen_sources']['hh400']['path'])
        blob=p.read_bytes()
        assert hashlib.sha256(blob).hexdigest()==P['frozen_sources']['hh400']['sha256']
        data=json.loads(blob)['rows'];assert len(data)==400
        return [dict(row=r['row'],split='HH',q=r['prompt'],aa=[r['response_1'],r['response_2']],w=r['winner']-1) for r in data]
    entries,rs,_,_=frozen_data();out=[]
    for e in entries:
        if e['split']=='train':continue
        if e['split']=='public':
            r=rs[e['row']];q=r['prompt'];aa=[r['response_1'],r['response_2']]
        else:
            r=ctrl()[e['row']];q=r['question'];aa=[r['A'],r['B']]
        out.append(dict(row=e['row'],split=e['split'],q=q,aa=aa,w=e['winner'],views=e['views']))
    return out

def summarize(rr):
    mass=[v for r in rr for v in r['Z']]
    def group(items):return dict(n=len(items),ok=sum(x['ok'] for x in items))
    return dict(**group(rr),agree=sum(x['pred'] is not None for x in rr),ties=sum(x['pred'] is None for x in rr),minZ=min(mass),meanZ=statistics.mean(mass),
        short=group([r for r in rr if r['delta']<0]),long=group([r for r in rr if r['delta']>0]),near=group([r for r in rr if r['near']]))
def run():
    fit=load(OUT/'formal/fit.json');assert fit['binding']==binding() and fit['candidate_step']==1277
    v=load(OUT/'formal/independent-fit.json');assert v['verified'] and v['adapter_sha256']==fit['adapter_sha256']
    cp=OUT/'formal/checkpoints/1277';assert sha(cp/'adapter_model.safetensors')==fit['adapter_sha256']
    if stage=='stage2':
        from check_gate import main as verify_development
        verify_development()
        assert load(OUT/'formal/independent-stage1.json')['passed']
    rows=cohort();m,t=base();digits=load(PARENT/'preflight/assets.json')['digits'];results={}
    arms=['SingleCal'] if stage=='stage1' else ['B0','SingleCal']
    start=time.time()
    for arm in arms:
        if arm=='SingleCal':m=PeftModel.from_pretrained(m,cp,is_trainable=False).requires_grad_(False).eval()
        recs=[]
        with torch.inference_mode():
            for j,r in enumerate(rows):
                loc=OUT/'formal'/stage/arm/(r['split']+'-'+str(r['row']))
                loc.mkdir(exist_ok=True,parents=True)
                target=loc/'last.safetensors';vfile={}
                raw={'row':r['row'],'split':r['split'],'Z':[],'scores':[],'p':[],'digit_logits':[],'source':[]}
                for i,a in enumerate(r['aa']):
                    text=j1.prompt_text(t,r['q'],a);ids,ds=j1.input_ids(t,text)
                    assert ds==digits and len(ids)<=4096
                    if 'views' in r:assert digest(ids)==r['views'][i]['ids_sha256']
                    z=m(input_ids=torch.tensor([ids],device='cuda'),use_cache=False,num_logits_to_keep=1).logits[0,-1]
                    scores=z.double()[digits];p=scores.softmax(0);s=(torch.arange(1,6,device='cuda',dtype=torch.double)*p).sum().item()
                    mass=(scores.logsumexp(0)-z.double().logsumexp(0)).exp().item()
                    assert 0<mass<=1+1e-12 and abs(j1.read_logits(z,digits)['expected']-s)<1e-12
                    vfile[str(i)]=z.cpu().contiguous()
                    raw['source'].append(dict(candidate=i,prompt_sha256=key(text),ids_sha256=digest(ids)))
                    raw['p'].append(p.tolist());raw['scores'].append(s);raw['Z'].append(mass);raw['digit_logits'].append(scores.tolist())
                save_file(vfile,str(target));w=r['w'];a,b=raw['scores']
                pred=0 if a>b else 1 if b>a else None
                la,lb=(len(r['aa'][i]) for i in (w,1-w))
                raw.update(winner=w,pred=pred,ok=int(w==pred),delta=la-lb,near=5*abs(la-lb)<=max(la,lb),raw_sha256=sha(target),binding=fit['binding'],adapter_sha256=fit['adapter_sha256'] if arm=='SingleCal' else None)
                put(loc/'receipt.json',raw);recs.append(raw)
                if (j+1)%20==0:progress(stage,j+1,len(rows),start,arm)
        results[arm]=recs
    # Recompute directions and mass from archived full-vocabulary tensors using NumPy.
    for arm,rr in results.items():
        for r in rr:
            path=OUT/'formal'/stage/arm/(r['split']+'-'+str(r['row']));stored=load(path/'receipt.json')
            assert stored==r and sha(path/'last.safetensors')==r['raw_sha256']
            tensors=load_file(str(path/'last.safetensors'))
            for k in range(2):
                x=tensors[str(k)].double().numpy();v=x[digits];a=np.exp(v-v.max());a/=a.sum()
                z=np.exp(v-x.max()).sum()/np.exp(x-x.max()).sum()
                assert abs(z-r['Z'][k])<1e-12 and abs(a@np.arange(1,6)-r['scores'][k])<1e-12 and np.max(np.abs(a-r['p'][k]))<1e-12
    current=[r for r in results['SingleCal'] if r['split']!='mechanical'];counts=summarize(current)
    if stage=='stage1':
        raw=load(PARENT/'preflight/B0.json')['rows'];b=[r for r in raw if r['split']=='public']
        assert [r['row'] for r in current]==[r['row'] for r in b]
        control=summarize([r for r in results['SingleCal'] if r['split']=='mechanical'])
        gain=boot_paired([int(r['correct']) for r in b],[r['ok'] for r in current])
        gates=dict(mechanical=control['ok']==4 and control['agree']==4,swap_agreement=counts['agree']>=232,short=counts['short']['ok']>=65,near=counts['near']['ok']>=49,long=counts['long']['ok']>=146)
        assert (counts['n'],counts['short']['n'],counts['near']['n'],counts['long']['n'])==(290,118,74,172)
        comparison=dict(controls=control,B0=load(PARENT/'preflight/independent-verification.json')['B0'])
    else:
        before=results['B0'];old=summarize(before)
        assert [r['row'] for r in current]==[r['row'] for r in before] and counts['n']==400
        sh,lg=counts['short'],counts['long'];gain=boot_paired([r['ok'] for r in before],[r['ok'] for r in current])
        gates=dict(swap_agreement=counts['agree']>=320,short=sh['n']>0 and 100*sh['ok']>=55*sh['n'] and sh['ok']>old['short']['ok'],long=lg['n']>0 and 100*lg['ok']>=80*lg['n'])
        comparison=dict(B0=old)
    gates.update(gain=gain['lo']>0,minZ=counts['minZ']>=.5,meanZ=counts['meanZ']>=.9)
    put('formal/'+stage+'.json',dict(passed=all(gates.values()),gates=gates,failed=[k for k,v in gates.items() if not v],actual=counts,paired_gain=gain,
        **comparison,independent_float64_logits_check=True,fit_sha256=fit['adapter_sha256'],wall_s=time.time()-start))
if __name__=='__main__':run()

