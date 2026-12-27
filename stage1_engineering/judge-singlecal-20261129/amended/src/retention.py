"""Original frozen generation panels and blinded rational-claim scoring, bound to SingleCal."""
import sys,time,json,hashlib,hmac,os
from fractions import Fraction
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
guard('retention')
from runtime import base,generate,messages,digest
from common import SEED
from validation import boot_paired
from retention_scores import tests,score_assistant,REFUSAL
from peft import PeftModel
import torch
FORM=OUT/'formal'
ROOT=ENG.parent
def pin(path,h):assert sha(path)==h
def dump(path,obj):put(path,obj)
def seal(path,obj):
    if path.exists():assert load(path)==obj
    else:put(path,obj)
def attach(model):
    fit=load(FORM/'fit.json');cp=FORM/'checkpoints/1277'
    assert fit['binding']==binding() and fit['candidate_step']==1277
    pin(cp/'adapter_model.safetensors',fit['adapter_sha256'])
    return PeftModel.from_pretrained(model,cp,is_trainable=False).requires_grad_(False).eval()


def panels():
    if not all(load(FORM/(k+'.json'))['passed'] for k in ('stage1','stage2')):raise RuntimeError('public gates')
    cfg=load(B/'evaluation-plan.json')['generation_retention']
    result={}
    for tag,n in [('IFEval',341),('GSM8K',600)]:
        s=cfg['source_pins'][tag];p=Path(s['path']);pin(p,s['sha256'])
        if tag=='IFEval':rows=[json.loads(t) for t in p.read_bytes().splitlines()]
        else:
            import pyarrow.parquet as pq
            rows=pq.read_table(p).to_pylist()
        order=sorted(range(len(rows)),key=lambda i:key(f'gen-guard:{SEED}:{tag}:{i}'))
        assert order[:200]==cfg['indices'][tag] and len(rows)==s['count']
        ids=order[200:200+n];assert len(set(ids))==n
        result[tag]=[(i,rows[i]) for i in ids]
    seal(FORM/'inputs/retention.json',dict(indices={k:[i for i,_ in rr] for k,rr in result.items()},
        frozen_before_generation=True,source_pins=cfg['source_pins'],prior200_excluded=True,seed=SEED,
        ordering='Continue gen-guard:{seed}:{benchmark}:{index} SHA256 order after original 200',
        decode='Original ordinary-chat, greedy, tokenizer EOS, 1024 token maximum',validator=sha(OLD/'validator-lock.json')))
    return result

def retain():
    start=time.time();data=panels();m,tok=base();count=0;receipts={}
    for arm in ('B0','SingleCal'):
        if arm=='SingleCal':m=attach(m)
        for task,entries in data.items():
            for i,row in entries:
                q=row['prompt' if task=='IFEval' else 'question'];pref=messages(tok,dict(prompt=q),'replay')
                dest=FORM/'raw/retention'/arm/task/(str(i)+'.json')
                if not dest.exists():
                    st=time.monotonic();ids=generate(m,tok,pref,1024)
                    assert 0<len(ids)<=1024 and tok.eos_token_id not in ids[:-1] and (ids[-1]==tok.eos_token_id or len(ids)==1024)
                    dump(dest,dict(arm=arm,kind=task,index=i,q_hash=key(q),prefix_hash=digest(pref),ids=ids,ids_hash=digest(ids),
                        text=tok.decode(ids,skip_special_tokens=True),eos=ids[-1]==tok.eos_token_id,tokens=len(ids),seconds=time.monotonic()-st))
                r=load(dest);assert r['prefix_hash']==digest(pref) and r['ids_hash']==digest(r['ids']) and r['text']==tok.decode(r['ids'],skip_special_tokens=True)
                count+=1;receipts[str(dest.relative_to(FORM))]=sha(dest);progress('retention',count,1882,start,arm+'/'+task)
    dump(FORM/'checks/retention-gpu.json',dict(cases=count,raw_hashes=receipts,peak_GiB=torch.cuda.max_memory_allocated()/2**30))

def pack(rows):
    root=FORM/'retention-blind';vault=root/'withheld';vault.mkdir(parents=True,exist_ok=True,mode=0o700)
    secret=vault/'key'
    if not secret.exists():
        with open(os.open(secret,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(os.urandom(32))
    def hashed(s):return hmac.new(secret.read_bytes(),s.encode(),hashlib.sha256).hexdigest()
    records=[];mapping={}
    for i,r in rows:
        for arm in ('B0','SingleCal'):
            f=FORM/'raw/retention'/arm/'GSM8K'/(str(i)+'.json');a=load(f);ident=hashed(f'{arm}/{i}')
            records.append(dict(response_id=ident,question=r['question'],response=a['text']))
            mapping[ident]=dict(arm=arm,index=i,gold=r['answer'].rsplit('####',1)[1].strip(),receipt=sha(f))
    seal(vault/'mapping.json',mapping);(vault/'mapping.json').chmod(0o600)
    # Include all responses; every ambiguous or multi-number case therefore gets double review.
    hashes={}
    for suffix in ('a','b'):
        dest=root/'packets'/('reviewer-'+suffix+'.jsonl');dest.parent.mkdir(exist_ok=True,parents=True)
        rec=sorted(records,key=lambda r:hashed(suffix+r['response_id']))
        text=''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rec)
        if dest.exists():assert dest.read_text()==text
        else:dest.write_text(text)
        hashes[suffix]=sha(dest)
    assert len(records)==len(mapping)==1200 and hashes['a']!=hashes['b']
    seal(root/'packet-verification.json',dict(n=1200,packets=hashes,content_fields=['response_id','question','response'],
        procedure=sha(ROOT/'analysis/judge-continuous-20261123/BLIND_RETENTION_REVIEW.md')))
    return mapping

def finish():
    assert tests()==load(OLD/'validator-lock.json')
    sample=panels();receipt=load(FORM/'checks/retention-gpu.json')
    for p,h in receipt['raw_hashes'].items():pin(FORM/p,h)
    proof=FORM/'retention-blind';mapping=pack(sample['GSM8K'])
    annotation=proof/'final-annotations.jsonl';join=proof/'main-adjudication.json'
    if not (annotation.exists() and join.exists()):
        put('progress.json',dict(stage='blind review',ready_packets=2,rows=1200,external_api_calls=0,needs='two independent reviews and blinded adjudication'))
        print('Blinded packets ready. The owner must freeze adjudications before revealing gold.');sys.exit(75)
    assert load(join)['final_sha256']==sha(annotation) and load(join)['frozen_while_blind']
    final={r['response_id']:r for r in map(json.loads,annotation.read_text().splitlines())}
    assert set(final)==set(mapping)
    graded={}
    for ident,row in mapping.items():
        x=final[ident];assert x['status'] in ('clear','ambiguous')
        # Any unresolved comparison of units is counted as ambiguous in the adjudication.
        clear=x['status']=='clear' and x['unit_compatible_with_asked_quantity'] is True
        ok=clear and Fraction(str(x['normalized_rational']))==Fraction(row['gold'].replace(',',''))
        graded[row['arm'],row['index']]=dict(ok=ok,ambiguous=not clear)
    result={};gates={}
    for task,rr in sample.items():
        rows={}
        for arm in ('B0','SingleCal'):
            out=[]
            for i,r in rr:
                raw=load(FORM/'raw/retention'/arm/task/(str(i)+'.json'));text=raw['text']
                s=score_assistant(task,r,text) if task=='IFEval' else graded[arm,i]
                out.append(dict(index=i,empty=not text.strip(),refusal=bool(REFUSAL.search(text)),length=len(text),eos=raw['eos'],tokens=raw['tokens'],**s))
            rows[arm]=out
        intervals={k:boot_paired(*[[int(r[k]) for r in rows[a]] for a in ('B0','SingleCal')]) for k in ('ok','empty','refusal')}
        bounds={a:dict(lower=sum(r['ok'] for r in rs),upper=sum(r['ok'] or r.get('ambiguous',False) for r in rs)) for a,rs in rows.items()}
        dest=FORM/'raw/retention'/('graded-'+task+'.json');dump(dest,rows)
        result[task]=dict(n=len(rr),paired=intervals,counts=bounds,grades_sha256=sha(dest))
        gates[task]=intervals['ok']['lo']>=-.05 and max(intervals[k]['hi'] for k in ('empty','refusal'))<=.05
    loss=any(v['paired']['ok']['hi']<-.05 or max(v['paired'][k]['lo'] for k in ('empty','refusal'))>.05 for v in result.values())
    passed=all(gates.values())
    dump(FORM/'retention.json',dict(verified=True,passed=passed,decision='pass' if passed else 'loss' if loss else 'inconclusive',
        gates=gates,results=result))

if __name__=='__main__':
    if not (FORM/'checks/retention-gpu.json').is_file():retain()
    finish()
