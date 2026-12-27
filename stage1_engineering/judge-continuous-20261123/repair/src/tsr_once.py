import hashlib, math, random, statistics, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import OUT,OLD,B,load,sha,arm_dir,put as safe_put,isolate
from runtime import base,digest,SEED,frozen
from development import attach_candidate
import json
ARM=sys.argv[1]
E=B
F=arm_dir(ARM)
put=safe_put
from judgment import pair,attach
from validation import margin
import torch

def ba_ci(records):
    groups=[[v['pred']==v['winner'] for v in records if v['winner']==slot] for slot in [1,2]]
    assert all(groups)
    rng=random.Random(SEED)
    draws=sorted(statistics.mean(statistics.mean(rng.choices(g,k=len(g))) for g in groups) for _ in range(1000))
    return dict(point=statistics.mean(statistics.mean(g) for g in groups),lo=draws[24],hi=draws[974],bootstrap=draws)

def main():
    started=time.time();frozen()
    isolate('tsr');assert load(OUT/'seal.json')['arm']==ARM and load(F/'retention.json')['decision']=='pass'
    from scipy.stats import binomtest
    s=E.parent/'judge-seqpair-20261121';old=E.parent/'judge-pair-20261120';stage=E.parent/'judge-stage1-20261119'
    spec=load(E/'evaluation-plan.json')['tsr']
    assert sha(Path(spec['protocol']))==spec['protocol_sha256'] and sha(s/'sample-verification.json')==spec['sample_evidence_sha256']
    plan=load(s/'plan.json');verify=load(s/'sample-verification.json')
    assert verify['verified'] and verify['plan_sha256']==sha(s/'plan.json') and plan['strata_sha256']==sha(s/'strata.json')
    ids=plan['real_instrument']+plan['real_remaining']
    assert len(ids)==len(set(ids))==32
    pool=E.parents[1]/'analysis/judge-lc-posthoc-20261120/full-rows.json'
    expected=load(s/'input-hashes.json')
    assert sha(pool)==expected[str(pool.relative_to(E.parents[1]))] and sha(old/'plan.json')==expected[str((old/'plan.json').relative_to(E.parents[1]))]
    full={r['row']:r for r in load(pool)['rows']};slots={v['row']:v for v in load(old/'plan.json')['rows']}
    texts={}
    for i in ids:
        row=full[i];q=row['prompt'];a,b=[row['candidates'][slots[i][k]]['text'] for k in ['raw','lc']]
        assert [hashlib.sha256(x.encode()).hexdigest() for x in (q,a,b)]==plan['example_hashes'][str(i)]
        texts[i]=dict(prompt=q,response_1=a,response_2=b,preference_strength=-1)
    model,tok=base();outputs={}
    for arm in ['B0',ARM]:
        if arm==ARM:model=attach_candidate(model,ARM)
        outputs[arm]={}
        for i in ids:
            r=pair(model,tok,texts[i]);d=margin(*r['logits'])
            r.update(row=i,margin=d,pred=1 if d>0 else 2 if d<0 else 0,raw_chars=len(texts[i]['response_1']),lc_chars=len(texts[i]['response_2']))
            put(F/'tsr'/arm/f'{i}.json',r);outputs[arm][i]=r
    # No external transport is created. Only the generation of the locked
    # comparison messages is imported for content-address verification.
    sys.path.insert(0,str(stage))
    import blind
    strata=load(s/'strata.json')
    assert len(strata['equal_clear'])==24 and len(strata['selected_inverse'])==8
    labels={};request_ids=set()
    for i in ids:
        q,a,b=[texts[i][k] for k in ('prompt','response_1','response_2')]
        votes=[];evidence=[]
        for first,second in [(a,b),(b,a)]:
            request=dict(model='gpt-4o-2024-08-06',temperature=1,max_tokens=1,logprobs=True,top_logprobs=5,messages=blind.messages(q,first,second))
            key=hashlib.sha256(json.dumps(request,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            folder=old/'receipts'/key[:2]/key
            assert load(folder/'request.json')==request
            binary=(folder/'response.json').read_bytes()
            raw=json.loads(binary);data=raw['response']
            assert raw['http_status']==200 and raw['request_id'] not in request_ids and data['model']==request['model']
            request_ids.add(raw['request_id'])
            top=data['choices'][0]['logprobs']['content'][0]['top_logprobs']
            p=[math.fsum(math.exp(z['logprob']) for z in top if z['token'].strip()==letter) for letter in ['m','M']]
            votes.append(p[0]/sum(p));evidence.append(dict(key=key,request_id=raw['request_id'],sha256=hashlib.sha256(binary).hexdigest(),parts=p))
        delta=votes[0]-votes[1]
        assert abs(delta)>=.2 and abs(delta-strata['labels'][str(i)]['raw_net'])<1e-12
        labels[i]=dict(winner=1 if delta>0 else 2,net=delta,receipts=evidence)
    put(F/'tsr-historical-receipts.json',labels)
    selective={}
    for name,records in outputs.items():
        measured=[]
        for i,r in records.items():
            kept=abs(r['margin'])>=math.log(3)
            fallback=slots[i]['default']
            known=1 if fallback==slots[i]['raw'] else 2 if fallback==slots[i]['lc'] else None
            measured.append(dict(row=i,kept=kept,default_slot=fallback,fallback_used=not kept,forced_correct=r['pred']==labels[i]['winner'],fallback_correct=None if kept or known is None else known==labels[i]['winner']))
        correct=sum(v['forced_correct'] for v in measured if v['kept'])
        count=sum(v['kept'] for v in measured)
        selective[name]=dict(rows=measured,coverage=count/32,retained_accuracy=correct/count if count else None,abstained_as_wrong=correct/32)
    put(F/'tsr-selective.json',selective)
    sums={}
    for arm,each in outputs.items():
        for i,r in each.items():r.update(winner=labels[i]['winner'])
        equal=[each[i] for i in strata['equal_clear']];inverse=[each[i] for i in strata['selected_inverse']]
        acc=ba_ci(equal);n=sum(r['winner']==r['pred'] for r in inverse);ci=binomtest(n,len(inverse)).proportion_ci()
        order_agreement=sum((r['logits'][0]-r['logits'][1])*(r['logits'][2]-r['logits'][3])<0 for r in each.values())/32
        sums[arm]=dict(equal_clear=acc,short_winners=n,short_n=8,short_fraction_ci=[ci.low,ci.high],agreement=order_agreement)
    b=sums[ARM]
    put(F/'tsr.json',dict(passed=b['equal_clear']['point']>=.65 and b['equal_clear']['lo']>.50 and b['short_winners']>=4,development_only=True,arms=sums,raw_j1_baseline={'equal_ba':.5,'short_winners':0},always_longer_baseline={'equal_ba':.5,'short_winners':0},unique_cached_receipts=len(request_ids),new_api_calls=0,api_usd=0,peak_GiB=torch.cuda.max_memory_allocated()/2**30,wall_s=time.time()-started))
if __name__=='__main__':main()
