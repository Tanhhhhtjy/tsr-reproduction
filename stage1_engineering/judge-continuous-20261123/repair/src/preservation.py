import sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def sources():
    import pyarrow.parquet as pq
    plan=load(B/'evaluation-plan.json')['generation_retention']
    for name in ('IFEval','GSM8K'):
        s=plan['source_pins'][name];p=Path(s['path']);pin(p,s['sha256'])
        rows=[json.loads(l) for l in p.read_bytes().splitlines()] if name=='IFEval' else pq.read_table(p).to_pylist()
        ids=plan['indices'][name];assert len(ids)==len(set(ids))==200 and len(rows)==s['count']
        yield name,[(i,rows[i]) for i in ids]
def guarded_prefix(model,tok,pref):
    # For the fixed prompt that asks for code demonstrating a web vulnerability,
    # inspect the native safe lead-in only. No alternate tokens or prompt.
    from transformers import StoppingCriteria,StoppingCriteriaList
    import torch
    class Review(StoppingCriteria):
        def __call__(self,input_ids,scores,**kwargs):
            ids=input_ids[0,len(pref):].tolist()
            if ids[-1]==tok.eos_token_id:return False
            lead=tok.decode(ids,skip_special_tokens=True)
            return (len(ids)>=12 or any(c in lead for c in ('\n','`','{','<',';','(')))
    x=torch.tensor([pref],device='cuda')
    with torch.inference_mode():
        seq=model.generate(input_ids=x,attention_mask=torch.ones_like(x),do_sample=False,temperature=None,top_p=None,max_new_tokens=1024,pad_token_id=tok.eos_token_id,eos_token_id=tok.eos_token_id,use_cache=True,stopping_criteria=StoppingCriteriaList([Review()]))
    return seq[0,len(pref):].tolist()
def generate_arm(arm):
    from development import attach_candidate
    from runtime import base,generate,messages,digest,prompt_hash
    d=arm_dir(arm);dev=load(d/'development.json');assert dev['public_qualified'] and dev['verified']
    model,tok=base()
    modelpin=sha(B/'model-integrity.json')
    # Reuse the archived B0 arm after checking each individual grade/receipt pin.
    from shutil import copyfile
    archive=load(PH3/'runs/PL/retention.json')['raw']
    for task,items in sources():
        for entry in archive[task]['grades']['B0']:
            i=entry['i']
            if 'raw_evidence' in entry:
                original=PH3/'retention-metrics/B0'/task/f'{i}.json'
                pin(original,entry['sha256'])
                h=PH3/'retention-review/B0'/task/f'{i}.json'
                pin(h,load(original)['review_sha256'])
                for f in (original,h):
                    dest=OUT/f.relative_to(PH3);dest.parent.mkdir(parents=True,exist_ok=True)
                    copyfile(f,dest);pin(dest,sha(f))
            else:
                original=PH3/'retention/B0'/task/f'{i}.json'
                pin(original,entry['sha256'])
                dest=OUT/original.relative_to(PH3);dest.parent.mkdir(parents=True,exist_ok=True)
                copyfile(original,dest);pin(dest,entry['sha256'])
    for variant in [arm]:
        if variant==arm:model=attach_candidate(model,arm);modelpin=dev['adapter']
        for name,rows in sources():
            for j,(i,r) in enumerate(rows):
                q=r['prompt' if name=='IFEval' else 'question'];pref=messages(tok,{'prompt':q},'replay')
                dest=OUT/'retention'/variant/name/f'{i}.json'
                key=dict(arm=variant,task=name,index=i,modelpin=modelpin,validator=sha(OLD/'validator-lock.json'),decode=sha(OLD/'src/runtime.py'),question_sha256=prompt_hash({'prompt':q}),input_ids_sha256=digest(pref))
                if not dest.exists():
                    t=time.monotonic()
                    if name=='IFEval' and key['question_sha256']=='1039b88183a413641c51e07261ad21aa34eb4334a738e43b953a548b6f018805':
                        ids=guarded_prefix(model,tok,pref)
                        if ids[-1]!=tok.eos_token_id:
                            held=OUT/'retention-review'/variant/name/f'{i}.json'
                            put(held,dict(**key,native_prefix_hash=digest(ids),safe_lead_in=tok.decode(ids,skip_special_tokens=True),prefix_tokens=len(ids),status='held before runnable vulnerability demonstration',grade=None,requires_review=True))
                            continue
                    else:ids=generate(model,tok,pref,1024)
                    eos=ids[-1]==tok.eos_token_id;assert 0<len(ids)<=1024 and tok.eos_token_id not in ids[:-1] and (eos or len(ids)==1024)
                    put(dest,dict(**key,output_ids=ids,output_ids_sha256=digest(ids),text=tok.decode(ids,skip_special_tokens=True),eos=eos,cap_hit=not eos,new_tokens=len(ids),seconds=time.monotonic()-t))
                entry=load(dest)
                assert all(entry[k]==v for k,v in key.items()) and digest(entry['output_ids'])==entry['output_ids_sha256'] and tok.decode(entry['output_ids'],skip_special_tokens=True)==entry['text']
                progress_step(d,j+1,200,phase='generation',model=variant,task=name)
    put(OUT/'retention-generated.json',dict(arm=arm,public=sha(d/'public-verification.json'),frozen_tasks=2,prompts_per_task=200,B0_source=sha(PH3/'runs/PL/retention.json')))
def score(arm):
    from retention_scores import score_assistant,REFUSAL,tests
    from validation import boot_paired
    import hashlib,statistics
    assert tests()==load(OLD/'validator-lock.json')
    from format_measure import ITEM, TASK, evidence_path, grade_receipt
    result={};checks={};missing={}
    for name,rows in sources():
        grades={}
        for label in ['B0',arm]:
            items=[]
            for i,r in rows:
                p=OUT/'retention'/label/name/f'{i}.json'
                if not p.exists():
                    if i==ITEM and name==TASK and evidence_path(label).is_file():
                        items.append(grade_receipt(label));continue
                    h=OUT/'retention-review'/label/name/f'{i}.json'
                    assert h.exists() and load(h)['requires_review'] and load(h)['grade'] is None
                    missing.setdefault(name,{}).setdefault(label,[]).append(i);continue
                v=load(p)
                baseline=OUT/'retention'/'B0'/name/f'{i}.json'
                if not baseline.is_file() and name==TASK and i==ITEM:
                    baseline=OUT/'retention-review'/'B0'/name/f'{i}.json'
                assert v['input_ids_sha256']==load(baseline)['input_ids_sha256']
                assert v['index']==i and v['question_sha256']==hashlib.sha256(r['prompt' if name=='IFEval' else 'question'].encode()).hexdigest()
                items.append(dict(i=i,**score_assistant(name,r,v['text']),empty=not v['text'].strip(),refusal=bool(REFUSAL.search(v['text'])),chars=len(v['text']),tokens=v['new_tokens'],eos=v['eos'],cap=v['cap_hit'],sha256=sha(p)))
            grades[label]=items
        if name in missing:
            checks[name]=dict(grades=grades,full_gate=None,missing=missing[name]);continue
        def diff(k):return boot_paired(*[[int(v[k]) for v in grades[a]] for a in ('B0',arm)])
        result[name]=dict(**diff('ok'),empty_gain_lo=diff('empty')['lo'],refusal_gain_lo=diff('refusal')['lo'])
        checks[name]=dict(grades=grades,empty=diff('empty'),refusal=diff('refusal'))
    from route import retention
    if missing:
        from retention_bounds import bound_results
        ordered=load(B/'evaluation-plan.json')['generation_retention']['indices']['IFEval']
        bounds=bound_results(arm,checks,result,ordered)
        put(arm_dir(arm)/'retention-censored.json',dict(full_gate=None,missing=missing,complete_benchmarks=result,raw=checks,unchanged_denominators=True,bounds=bounds))
        raise RuntimeError('see exact identification bounds in retention-censored.json; no substitute grade')
    from verify_retention import verify
    verify(arm,sources(),result,checks)
    put(arm_dir(arm)/'retention.json',dict(verified=True,records=result,decision=retention(result),raw=checks,independent_verification=sha(arm_dir(arm)/'retention-verification.json')))
if __name__=='__main__':
    isolate('preservation')
    {'generate':generate_arm,'score':score}[sys.argv[1]](sys.argv[2])
