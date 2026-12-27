import collections,hashlib,math,statistics as st,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from validation import margin,metrics,boot_paired
from common import norm,turns,read_rows,messages
from transfer_profile import classify
def h(v):return hashlib.sha256(v.encode()).hexdigest()
def stats(values):
    mass=[o['z_ab'] for r in values for o in r['orders']]
    agreement=[(r['logits'][0]-r['logits'][1])*(r['logits'][2]-r['logits'][3])<0 for r in values]
    return dict(n=len(values),min_z=min(mass),mean_z=st.mean(mass),agreement=st.mean(agreement),low_fraction=st.mean(abs(margin(*r['logits']))<math.log(3) for r in values))
def public_frame(tok):
    import pyarrow.parquet as pq
    meta=load(OUT/'checks/public-asset-history.json');p=Path(meta['asset']['path']);pin(p,meta['asset']['sha256'])
    src=W.parent/'judge-causal-mask-20261122/work/rb1.parquet.source.json';version=load(src)
    assert version['sha256']==meta['asset']['sha256']
    rows=pq.read_table(p).to_pylist()
    prohibited={int(v[2].split(':')[-1]) for v in load(B/'overlaps.json') if v[2].startswith('ref:RewardBench:')}
    screen=load(OUT/'checks/public-prompt-screen.json')
    assert screen['verified'] and screen['source']==version
    prohibited.update(screen['excluded'])
    neighbors=collections.defaultdict(set)
    for a,b in screen['near_duplicate_edges']:neighbors[a].add(b);neighbors[b].add(a)
    selected_indices=set()
    # Historical B1 audit used a full threshold join. Also exclude matching response bodies.
    hist=read_rows();texts={h(norm(r[k])) for r in hist for k in ['response_1','response_2']}
    seen=set();items=[];removed=collections.Counter()
    for i in sorted(range(len(rows)),key=lambda i:h('rewardbench-transfer-v1/'+str(i))):
        r=rows[i];q=r['prompt'];a=r['chosen'];b=r['rejected']
        kind=None
        if i in prohibited:kind='prior exact/near prompt'
        elif h(norm(a)) in texts or h(norm(b)) in texts:kind='prior answer'
        elif h(norm(q)) in seen or neighbors[i]&selected_indices or norm(a)==norm(b):kind='duplicate'
        else:
            x=dict(prompt=q,response_1=a,response_2=b,preference_strength=-1)
            try:fits=all(len(messages(tok,x,'judge',f)[0])+1<=4096 for f in (False,True))
            except ValueError:fits=False
            if not fits:kind='incompatible context'
        if kind:removed[kind]+=1;continue
        seen.add(h(norm(q)));selected_indices.add(i);items.append((i,r))
    selected=items[:400]
    assert selected
    samples={}
    for j,(i,r) in enumerate(selected):
        win=1+j%2
        samples[i]=dict(prompt=r['prompt'],response_1=r['chosen' if win==1 else 'rejected'],response_2=r['rejected' if win==1 else 'chosen'],preference_strength=-1 if win==1 else 1,subset=r['subset'])
    put(OUT/'public-transfer-frame.json',dict(classification=meta['independence'],source=version,design='first 400 unique eligible prompts by frozen hash order, alternating winner slot',remaining=len(items),screen_sha256=sha(OUT/'checks/public-prompt-screen.json'),removed=dict(removed),ids=list(samples),qhash=[h(samples[i]['prompt']) for i in samples],history_sha256=sha(OUT/'checks/public-asset-history.json'),residual='Mixed benchmark origins, semantic duplicates and undisclosed pretraining exposure unresolved.'))
    return samples
def run(arm,action):
    isolate('transfer')
    from runtime import base
    from judgment import pair,attach
    from development import attach_candidate
    assert load(OUT/'seal.json')['arm']==arm
    d=arm_dir(arm);model,tok=base()
    if action=='public-transfer':
        rows=public_frame(tok);labels=['B0','B1',arm]
    else:
        pool=ROOT/'analysis/judge-lc-posthoc-20261120/full-rows.json';old=W.parent/'judge-pair-20261120/plan.json'
        exp=load(W.parent/'judge-seqpair-20261121/input-hashes.json')
        for p in (pool,old):pin(p,exp[str(p.relative_to(ROOT))])
        source={r['row']:r for r in load(pool)['rows']};rows={}
        for s in load(old)['rows']:
            if s['raw']==s['lc']:continue
            i=s['row'];r=source[i];a,b=[r['candidates'][s[k]]['text'] for k in ('raw','lc')]
            rows[i]=dict(prompt=r['prompt'],response_1=a,response_2=b,preference_strength=-1)
        assert len(rows)==158
        labels=['B0',arm]
    result={};bits={}
    for tag in labels:
        if tag=='B1':model=attach(model)
        if tag==arm:
            if 'B1' in labels:model=model.unload()
            model=attach_candidate(model,arm)
        vals=[];groups=collections.defaultdict(list)
        for no,(i,item) in enumerate(rows.items(),1):
            p=d/action/tag/f'{i}.json'
            if not p.exists():put(p,pair(model,tok,item))
            r=load(p);vals.append(r)
            if action=='public-transfer':r.update(winner=1 if item['preference_strength']<0 else 2);groups[item['subset']].append(r)
            else:
                a,b=(len(item[k]) for k in ('response_1','response_2'))
                groups[('near' if 5*abs(a-b)<=max(a,b) else 'far')+('/multi' if len(turns(item['prompt']))>1 else '/single')].append(r)
            if no%10==0:progress_step(d,no,len(rows),phase=action,model=tag)
        result[tag]=dict(overall=stats(vals),strata={g:stats(a) for g,a in groups.items()})
        if action=='public-transfer':
            result[tag]['mixed_source_accuracy']=metrics(vals)
            result[tag]['subset_quality']={k:metrics(v) for k,v in groups.items()}
            bits[tag]=[int((1 if (m:=margin(*r['logits']))>0 else 2 if m<0 else 0)==r['winner']) for r in vals]
        else:
            public=load(B/'schedule.json')['validation_direct'];folder=d/'public' if tag==arm else OLD/'public/B0'
            ref=stats([load(folder/f'{i}.json') for i in public]);result[tag].update(public_profile=ref,attribution=classify(result[tag]['overall'],ref))
    extra=dict(gains={k:boot_paired(bits[k],bits[arm]) for k in ('B0','B1')},development_only=True) if bits else {}
    put(d/(action+'.json'),dict(arm=arm,verified=True,rows=len(rows),profiles=result,api_calls=0,**extra))
if __name__=='__main__':run(sys.argv[2],sys.argv[1])
