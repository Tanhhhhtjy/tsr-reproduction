"""CPU-only joins, independent native-score recomputation, unchanged integer gates."""
from pathlib import Path
import sys,re,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
sys.path.insert(0,str(R/'src'))
from contract import design
import gates,recount

def score_row(tok,ids,rows):
    import numpy as np
    # Locate the same first legal mark via a separate walk of actual token boundaries.
    text=tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    match=re.search(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))',text)
    if match is None:
        assert design.first_score(tok,ids) is None
        return dict(u=None,Z=None,digit=None,prefix=None)
    prefix=text[:match.start(1)];digit=int(match[1])
    j=next(i for i,x in enumerate(ids) if x==15+digit and tok.decode(ids[:i],skip_special_tokens=False,clean_up_tokenization_spaces=False)==prefix)
    assert tok.encode(prefix+str(digit),add_special_tokens=False)==tok.encode(prefix,add_special_tokens=False)+[15+digit]
    assert (j,digit)==design.first_score(tok,ids)
    v=rows[j].double().numpy();w=np.exp(v[15:21]-max(v[15:21]));u=w.dot(np.arange(6))/w.sum()
    z=np.exp(v[15:21]-max(v)).sum()/np.exp(v-max(v)).sum()
    a,b,_=design.distribution(v);assert abs(a-u)<1e-12 and abs(b-z)<1e-12
    return dict(u=float(u),Z=float(z),prefix=ids[:j],digit=digit)
def audit_raw(stage):
    import torch,numpy as np
    from transformers import AutoTokenizer
    from safetensors.torch import load_file
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False);torch.set_num_threads(1)
    p=protocol();out=output_dir(stage);values={};unique={};rows_h={};times=[]
    pack=read(F/'checks'/('package-'+GENERATIONS[stage][0]+'.json'));inp=stage_input(stage)
    assert pack['files']==files(inp)
    expected_weight=model_hash(stage);jobs=request_list(stage)
    assert {f.name for f in out.iterdir() if f.is_dir()}=={request_id(r,rep) for r,rep in jobs}
    for r,rep in jobs:
        d=out/request_id(r,rep);rr=read(d/'receipt.json');tensor=d/'logits.safetensors'
        assert rr['key']==r['key'] and rr['repeat']==rep and rr['layout']==r['layout'] and rr['model']==expected_weight and rr['protocol']==PIN and rr['stage']==stage and rr['package_sha256']==sha(F/'checks'/('package-'+GENERATIONS[stage][0]+'.json'))
        assert sha(tensor)==rr['logits_sha256']
        raw=load_file(str(tensor))['logits'];ids=rr['output_ids'];cap=384 if stage=='dialogue' else 10
        assert rr['cap']==cap and 0<len(ids)<=cap and raw.shape==(len(ids),152064) and torch.isfinite(raw).all()
        assert raw.argmax(dim=1).tolist()==ids and not any(x in EOS for x in ids[:-1])
        eos=ids[-1] in EOS;assert (eos or len(ids)==cap) and rr['stop']==('EOS' if eos else 'CAP')
        s=score_row(tok,ids[:-1] if eos else ids,raw) if stage!='dialogue' else dict(tokens=len(ids),stop=rr['stop'])
        if rep:
            orig=unique[r['key']]
            assert ids==orig['output_ids'] and values[r['key']]==s and torch.equal(raw,load_file(str(out/('u-'+r['key'])/'logits.safetensors'))['logits'])
        else:values[r['key']]=s;unique[r['key']]=rr
        rows_h[request_id(r,rep)]=sha(d/'receipt.json');times.append(rr['elapsed'])
    seal(F/'checks'/(stage+'-values.json'),values)
    seal(F/'checks'/(stage+'-seal.json'),dict(weight=expected_weight,protocol=PIN,receipts=rows_h,values=sha(F/'checks'/(stage+'-values.json')),request_seconds=sum(times),repeats=GENERATIONS[stage][2]))
    return values

def intact_raw(stage):
    sealpath=F/'checks'/(stage+'-seal.json')
    result=read(sealpath);out=output_dir(stage)
    assert result['protocol']==PIN and result['weight']==model_hash(stage)
    assert sha(F/'checks'/(stage+'-values.json'))==result['values']
    assert {d.name for d in out.iterdir() if d.is_dir()}==set(result['receipts'])
    for key,h in result['receipts'].items():
        receipt=out/key/'receipt.json'
        assert sha(receipt)==h and sha(receipt.parent/'logits.safetensors')==read(receipt)['logits_sha256']

def get(stage):
    path=F/'checks'/(stage+'-values.json');assert sha(path)==read(F/'checks'/(stage+'-seal.json'))['values']
    return {k:(v['u'],v['Z']) for k,v in read(path).items()}

def decision(stage):
    vals=audit_raw(stage)
    if stage in ('raw-held','cal-held','prefix'):
        zs=[v['Z'] for v in vals.values()];threshold=1536 if stage=='prefix' else 730
        observed=[z for z in zs if z is not None]
        ok=gates.instrument(zs,GENERATIONS[stage][1],threshold)
        return ('NEXT' if ok else 'STOP_D0'),dict(valid=len(observed),n=len(zs),min_Z=min(observed,default=None),mean_Z=sum(observed)/len(observed) if observed else None)
    if stage=='dialogue':return 'NEXT',dict(n=len(vals),EOS=sum(v['stop']=='EOS' for v in vals.values()),CAP=sum(v['stop']=='CAP' for v in vals.values()))
    if stage=='terminal-held':
        scores=[get(s) for s in ('raw-held','cal-held',stage)]
        health=[]
        for table in scores:
            vals=[z for u,z in table.values()]
            ok=gates.instrument(vals,768,730)
            assert recount.healthy(table.values(),730)==ok
            health.append(dict(n=len(vals),valid=sum(z is not None for z in vals),passed=ok))
        if not all(item['passed'] for item in health):
            seal(F/'checks/closed-source-results.json',dict(health=health,content='UNMEASURED'))
            return 'STOP_CLOSED_INSTRUMENT',dict(health=health)
        pairs=read(R/'private/held-pairs.json')
        route,metrics=gates.closed(pairs,*scores)
        source_data={}
        for s,sc in zip(('raw','cal','terminal'),scores):
            health,flags,styles,types=gates.source_flags(pairs,sc)
            source_data[s]={}
            for r in pairs:
                src=r['source'];a,b=(sc[k][0] for k in r['keys']);j=r['winner_slot']
                source_data[s].setdefault(src,dict(family=r['family'],style=styles[src],label_type=types[src],both=flags[src],views=[]))['views'].append(dict(id=r['id'],variant=r['variant'],winner_slot=j,slots=[a,b],margin=None if None in (a,b) else (a-b)*(1-2*j)))
        seal(F/'checks/closed-source-results.json',source_data)
        independent,details=recount.closed(pairs,scores);out='NEXT' if route=='REGRESSION' else route
        assert independent==out
        if details:
            assert details['counts']==[metrics['counts'][k] for k in ('all','dual','discrete','natural_cot')]
            assert details['net']==[t['net'] for t in metrics['paired_vs_raw_cal']]
        truth={s['source']:s for s in read(R/'private/held-truth.json')}
        breakdown={}
        for model,rows in source_data.items():
            from collections import Counter
            bins={}
            for src,row in rows.items():
                first=truth[src]['rows'][0]
                for dim,val in [('family',row['family']),('style',row['style']),('label_type',row['label_type']),('first_variant_winner_slot',first['slot']),('max_input_digits',max(len(str(x)) for x in first['operands']))]:
                    n=bins.setdefault(dim,{}).setdefault(str(val),[0,0]);n[0]+=int(row['both']);n[1]+=1
            breakdown[model]=bins
        return out,dict(**metrics,independent=details,source_slices=breakdown)
    if stage=='regression':
        ok,m,intervals=gates.regression(read(CAL/'formal/verification/public-pairs.json'),get(stage),read(R/'private/public-strata.json'))
        out='NEXT' if ok else 'STOP_REGRESSION'
        check,detail=recount.regression(read(CAL/'formal/verification/public-pairs.json'),get(stage))
        assert check==out and detail['lower']==[m['base_lo'],m['cal_lo']]
        return out,dict(metrics=m,paired=intervals,independent=detail)
    texts=read(F/'checks/pool-texts.json');slots=get(stage)
    groups=[[(*slots[k+'_'+str(i)],t) for i,t in enumerate(texts['groups'][k])] for k in texts['order']]
    details=[design.group_diagnostics([s for s,z,t in g],[t for s,z,t in g]) for g in groups]
    out='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY' if gates.pool(groups) else 'STOP_POOL'
    check,independent=recount.pool(groups)
    assert check==out and independent==dict(legal=sum(d['legal'] for d in details),wide=sum(d['spread_group'] for d in details))
    return out,dict(**independent,details=details)
