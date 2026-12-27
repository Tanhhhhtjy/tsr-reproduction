"""Join labels only after every required raw endpoint is sealed. Decode/score the full native arrays on CPU."""
from paths import *
import collections,math,re
import numpy as np
import torch
from safetensors import safe_open
from transformers import AutoTokenizer
sys.path.insert(0,str(HOME/'src'));from evaluate import closed_panel
from core import parent
sys.path.insert(0,str(ENG/'judge-qwen-self-20261130/src'));from design import first_score
import importlib.util
def external(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
sys.path.insert(0,str(SUP/'src'));decision=external('adjusted',SUP/'src/decision.py')
GROUPS={'closed':['closed-base','closed-terminal','closed-raw-D','closed-Cal-D'],'public':['public-terminal'],'pool':['pool-terminal']}
def main(panel):
    # All endpoints for the panel must seal before its label join.
    for st in GROUPS[panel]:
        cfg=read(RUN/'checks'/f'{st}-tasks.json')
        assert all((RUN/'raw'/st/g['id']/'done.json').is_file() for g in cfg['groups'])
    torch.set_num_threads(1)
    tk=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    allvals={};pins={};tokens={}
    for st in GROUPS[panel]:
        cfg=read(RUN/'checks'/f'{st}-tasks.json');assert cfg['full'] and cfg['protocol']==PIN
        package=RUN/'inputs'/cfg['package'];seal=read(package/'seal.json');index=read(package/'index.json');assert filehash(package/'seal.json')==cfg['seal']
        vals={};ts=[]
        for job in cfg['groups']:
            d=RUN/'raw'/st/job['id'];done=read(d/'done.json');assert done['keys']==job['keys'] and done['protocol']==PIN and done['seal']==cfg['seal']
            for k in job['keys']:
                fd=d/k;f=fd/'full.safetensors';r=read(fd/'receipt.json');ids=r['ids'];assert r['binding']==dict(key=k,model=cfg['model'],tokenizer=seal['tokenizer'],instruction=seal['instruction'],layout=index[k]['layout'],runtime=cfg['runtime'],batch=job['b'],context=cfg['context']) and filehash(f)==r['full_logits_sha256']
                with safe_open(f,framework='pt',device='cpu') as h:
                    y=h.get_tensor('rows');assert y.shape==(len(ids),152064) and y.argmax(1).tolist()==ids and torch.isfinite(y).all()
                    stop=ids[-1] in (151643,151645);content=ids[:-1] if stop else ids
                    assert max(len(ids),1)<=cfg['cap'] and r['stop']==('EOS' if stop else 'CAP') and (stop or len(ids)==cfg['cap'])
                    if cfg['cap']==10:
                        m=first_score(tk,content);j=None if m is None else m[0]
                    else:
                        j=next((idx for idx,t in enumerate(content) if 15<=t<=20 and re.search(r'Score:\s*\Z',tk.decode(content[:idx],skip_special_tokens=False,clean_up_tokenization_spaces=False))),None)
                    if j is None:vals[k]=[None,None,None]
                    else:
                        a=y[j].double().numpy();u,z=parent.utility(a,1);v,_=parent.utility(a,3)
                        # Independent torch full-vocabulary recomputation from the pinned row.
                        d6=y[j,15:21].double();assert abs(float(torch.dot(torch.arange(6,dtype=torch.double),(d6/3).softmax(0)))-v)<1e-12
                        assert abs(float(y[j].double().softmax(0)[15:21].sum())-z)<1e-12
                        vals[k]=[u,v,z]
                pins[st+'/'+k]=[filehash(fd/'receipt.json'),r['full_logits_sha256']];ts.append([len(ids),r['stop'],j])
        allvals[st]=vals;tokens[st]=ts
    save(RUN/'checks'/f'{panel}-raw-hashes.json',pins);save(RUN/'panels'/f'{panel}-directions.json',allvals)
    save(RUN/'checks'/f'{panel}-directions-integrity.json',dict(verified=True,count=len(pins),pin_sha=filehash(RUN/'checks'/f'{panel}-raw-hashes.json'),token_counts=tokens,shapes_argmax_stops_and_two_utilities=True,protocol=PIN))
    if panel=='closed':
        closed=read(V/'data/held-mapping.json')
        remap={'raw_verify':'closed-base','terminal':'closed-terminal','raw_D':'closed-raw-D','Cal_D':'closed-Cal-D'}
        a={name:{k:(nums[0 if name in ('raw_D','Cal_D') else 1],nums[2]) for k,nums in allvals[ss].items()} for name,ss in remap.items()}
        cl=closed_panel(closed,a)
        health=cl['health']
        status='MODEL_INSTRUMENT_FAIL' if not health['terminal'] else 'INCOMPLETE' if not all(health.values()) else 'PASS' if cl['scientific_pass'] else 'FAIL'
        details={}
        for name,ss in remap.items():
            for idx,tau in enumerate((1,3)):
                grouped=collections.defaultdict(dict)
                for v in closed:
                    values=[allvals[ss][k][idx] for k in v['keys']]
                    w=v['winner_slot'];ok=None not in values and values[w]>values[1-w]
                    grouped[v['source']][v['variant']]=bool(ok)
                details[name+'/'+str(tau)]={k:all(x.values()) for k,x in grouped.items()}
        term=details['terminal/3'];by_family={}
        for fam in sorted({v['family'] for v in closed}):
            keys={v['source'] for v in closed if v['family']==fam};by_family[fam]={}
            for name,native in [('raw_verify',3),('raw_D',1),('Cal_D',1)]:
                baseline=details[name+'/'+str(native)]
                by_family[fam][name]=dict(n=len(keys),gained=sum(term[k] and not baseline[k] for k in keys),lost=sum(baseline[k] and not term[k] for k in keys),terminal=sum(term[k] for k in keys),control=sum(baseline[k] for k in keys))
        save(RUN/'panels/closed.json',{**cl,'status':status,'per_source':details,'by_family':by_family})
        return
    src=ENG/'judge-verify-then-score-20261206';data=read(src/'public/truth.json');coh=read(SUP/'cohorts.json')
    public=[v for v in data['public'] if v['id'] in coh['public_ids']];pool=[v for v in data['pool'] if v['id'] in coh['pool_ids']]
    if panel=='public':
        anchors=[v for v in read(src/'truth.json') if v['group']=='anchor']
        def counts(views,index=1):
            vals=allvals['public-terminal'];xs={};zs=[]
            for v in views:
                uv=[vals[k][index] for k in v['keys']];nz=None not in uv and uv[0]!=uv[1];i=v.get('winner_slot',v.get('winner'))
                xs[v['id']]=[nz and uv[i]>uv[1-i],nz];zs.extend(vals[k][2] for k in v['keys'] if vals[k][2] is not None)
            return dict(n=len(views),correct=sum(x[0] for x in xs.values()),short=sum(xs[v['id']][0] for v in views if v.get('short')),long=sum(xs[v['id']][0] for v in views if v.get('short')==False),near=sum(xs[v['id']][0] for v in views if v.get('near')),strict=sum(x[1] for x in xs.values()),valid=len(zs),min_Z=min(zs,default=None),mean_Z=sum(zs)/len(zs) if zs else None),xs
        pc,flags=counts(public);ac,_=counts(anchors);references=read(SUP/'control-rows.json')
        comparisons={s:decision.paired(references[s]['public']['3' if s=='raw_verify' else '1']['per_pair'],flags) for s in references}
        def delta_stats(ids,control):
            diff=[int(flags[k][0])-int(control[k][0]) for k in ids]
            return dict(n=len(diff),gained=diff.count(1),lost=diff.count(-1),net=sum(diff))
        slices={kind:[v['id'] for v in public if accepted(v)] for kind,accepted in [('all',lambda v:True),('short',lambda v:v['short']),('long',lambda v:not v['short']),('near',lambda v:v['near'])]}
        strata={s:{tau:{c:delta_stats(ids,record['public'][tau]['per_pair']) for c,ids in slices.items()} for tau in ('1','3')} for s,record in references.items()}
        ok=decision.public_gate(pc,ac,comparisons['raw_D']['one_sided_lower95'],comparisons['Cal_D']['one_sided_lower95'])
        health=decision.check_health(pc['valid'],544,523,pc['min_Z'],pc['mean_Z']) and decision.check_health(ac['valid'],8,8,ac['min_Z'],ac['mean_Z'])
        save(RUN/'panels/public.json',dict(status='MODEL_INSTRUMENT_FAIL' if not health else 'PASS' if ok else 'FAIL',public=pc,anchors=ac,paired=comparisons,slice_transitions=strata,tau1_public=counts(public,0)[0],tau1_anchors=counts(anchors,0)[0],flags=flags,thresholds=read(SUP/'gates.json')['public']))
        return
    metrics={};vals=allvals['pool-terminal'];zs=[v[2] for v in vals.values() if v[2] is not None]
    h=dict(min_Z=min(zs,default=None),mean_Z=sum(zs)/len(zs) if zs else None)
    for i,tau in enumerate((1,3)):
        stats={}
        for q in pool:
            slots=q['slots'];us=[vals[v['key']][i] for v in slots];valid=sum(v['nonblank'] and u is not None for v,u in zip(slots,us));stats[q['id']]={**parent.pool_group(slots,us),'valid':valid}
        metrics[str(tau)]=dict(groups=stats,legal=sum(v['pair'] is not None for v in stats.values()),legal_wide=sum(v['wide'] for v in stats.values()),legal_wide010=sum(v['wide_010'] for v in stats.values()),unfiltered_wide=sum(v['spread'] is not None and v['spread']>=.30 for v in stats.values()),unfiltered_wide010=sum(v['spread'] is not None and v['spread']>=.10 for v in stats.values()),valid=sum(v['valid'] for v in stats.values()))
    g=metrics['3'];ok=decision.pool_gate(g['groups'],h);health=decision.check_health(g['valid'],105,101,h['min_Z'],h['mean_Z']) and min(v['valid'] for v in g['groups'].values())>=6
    save(RUN/'panels/pool.json',dict(status='MODEL_INSTRUMENT_FAIL' if not health else 'PASS' if ok else 'FAIL',counts=metrics,health=h,feasible=10,groups=15,original_groups=16,thresholds=read(SUP/'gates.json')['pool']))
if __name__=='__main__':main(sys.argv[1])
