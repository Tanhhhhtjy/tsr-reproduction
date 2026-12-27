"""Measure only the frozen 24+8 pairs after the three previous passes."""
import sys,json,hashlib,math,random,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
guard('tsr')
from runtime import base
from peft import PeftModel
from safetensors.torch import save_file
import torch
import j1


def boot(rows):
    groups=[[int(r['pred']==r['winner']) for r in rows if r['winner']==v] for v in (1,2)];assert all(groups)
    rng=random.Random(20261123)
    samples=sorted(statistics.mean(statistics.mean(rng.choices(g,k=len(g))) for g in groups) for _ in range(1000))
    return dict(point=statistics.mean(map(statistics.mean,groups)),lo=samples[24],hi=samples[974],bootstrap=samples)

def read_votes(i,q,a,b,strata,root):
    sys.path.append(str(ENG/'judge-stage1-20261119'))
    import blind
    evidence=[];votes=[]
    for x,y in ((a,b),(b,a)):
        request=dict(model='gpt-4o-2024-08-06',temperature=1,max_tokens=1,logprobs=True,top_logprobs=5,messages=blind.messages(q,x,y))
        h=hashlib.sha256(json.dumps(request,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();p=root/h[:2]/h
        assert load(p/'request.json')==request
        rec=load(p/'response.json');r=rec['response'];assert rec['http_status']==200 and r['model']==request['model']
        top=r['choices'][0]['logprobs']['content'][0]['top_logprobs']
        m,M=[math.fsum(math.exp(t['logprob']) for t in top if t['token'].strip()==c) for c in ('m','M')]
        votes.append(m/(m+M));evidence.append(dict(request=h,request_id=rec['request_id'],sha256=sha(p/'response.json')))
    net=votes[0]-votes[1];assert abs(net)>=.2 and abs(net-strata['labels'][str(i)]['raw_net'])<1e-12
    return dict(winner=1 if net>0 else 2,raw_net=net,evidence=evidence)

def main():
    gates={k:sha(OUT/('formal/'+k+'.json')) for k in ('stage1','stage2','retention') if load(OUT/('formal/'+k+'.json'))['passed']}
    assert len(gates)==3
    fit=load(OUT/'formal/fit.json');cp=OUT/'formal/checkpoints/1277'
    assert fit['binding']==binding() and sha(cp/'adapter_model.safetensors')==fit['adapter_sha256']
    sealed=dict(adapter=fit['adapter_sha256'],step=1277,gates=gates)
    dest=OUT/'formal/seal.json'
    if dest.exists():assert load(dest)==sealed
    else:put(dest,sealed)
    cfg=load(B/'evaluation-plan.json')['tsr'];s=ENG/'judge-seqpair-20261121';old=ENG/'judge-pair-20261120'
    assert sha(Path(cfg['protocol']))==cfg['protocol_sha256'] and sha(s/'sample-verification.json')==cfg['sample_evidence_sha256']
    vf=load(s/'sample-verification.json');assert sha(s/'plan.json')==vf['plan_sha256'];plan=load(s/'plan.json')
    assert sha(s/'strata.json')==plan['strata_sha256'];st=load(s/'strata.json')
    eq,short=st['equal_clear'],st['selected_inverse'];ids=eq+short
    assert len(set(ids))==32 and len(eq)==24 and set(ids)==set(plan['real_instrument']+plan['real_remaining'])
    source=ENG.parent/'analysis/judge-lc-posthoc-20261120/full-rows.json'
    expected=load(s/'input-hashes.json')
    for p in (source,old/'plan.json'):assert sha(p)==expected[str(p.relative_to(ENG.parent))]
    pool={r['row']:r for r in load(source)['rows']};pairs={r['row']:r for r in load(old/'plan.json')['rows']}
    m,t=base();m=PeftModel.from_pretrained(m,cp,is_trainable=False).requires_grad_(False).eval()
    result=[];all_ids=set();digits=load(PARENT/'preflight/assets.json')['digits']
    with torch.inference_mode():
        for i in ids:
            p=pool[i];pair=pairs[i];q=p['prompt'];a,b=[p['candidates'][pair[k]]['text'] for k in ('raw','lc')]
            assert [key(x) for x in (q,a,b)]==plan['example_hashes'][str(i)]
            dest=OUT/'formal/tsr-raw'/str(i);ready=dest/'receipt.json'
            if ready.exists():r=load(ready)
            else:
                dest.mkdir(parents=True,exist_ok=True);v={};scores=[];mass=[];hashes=[]
                for k,ans in enumerate((a,b)):
                    text=j1.prompt_text(t,q,ans);xx,ds=j1.input_ids(t,text);assert ds==digits
                    val=m(input_ids=torch.tensor([xx],device='cuda'),use_cache=False,num_logits_to_keep=1).logits[0,-1]
                    z=val.double()[ds];scores.append((z.softmax(0)*torch.arange(1,6,device='cuda',dtype=torch.double)).sum().item())
                    mass.append(j1.read_logits(val,ds)['Z']);v[str(k)]=val.cpu().contiguous();hashes.append(digest(xx))
                save_file(v,str(dest/'last.safetensors'));r=dict(row=i,scores=scores,Z=mass,token_hashes=hashes,raw_hash=sha(dest/'last.safetensors'),
                    pred=1 if scores[0]>scores[1] else 2 if scores[1]>scores[0] else 0,**read_votes(i,q,a,b,st,old/'receipts'))
                put(ready,r)
            assert sha(dest/'last.safetensors')==r['raw_hash'];all_ids.update(v['request_id'] for v in r['evidence'])
            result.append(r)
    assert len(all_ids)==64
    stratum=boot([r for r in result if r['row'] in eq]);hits=sum(r['pred']==r['winner'] for r in result if r['row'] in short)
    checks=dict(equal_point=stratum['point']>=.65,equal_lower=stratum['lo']>.50,short=hits>=4)
    put('formal/tsr.json',dict(passed=all(checks.values()),gates=checks,equal_clear=stratum,short_ok=hits,short_n=8,
        cached_unique_directions=64,new_external_requests=0,development_only=True,sealed=sealed))
if __name__=='__main__':main()
