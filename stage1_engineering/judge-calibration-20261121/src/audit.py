import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from damage import propose,verify,layout,donors
from collections import Counter,defaultdict
import time
import assets
import replay

def prompts(rows):return {norm(r['prompt']) for r in rows}
def answers(rows):return {norm(c['text']) for r in rows for c in r['candidates']}
def pct(a,b):return a/b if b else None

def isolate(rows,blocked_prompts,blocked_answers):
    used_q=set();q_omits=[];seen={};omits=[];out=[]
    for r in sorted(rows,key=lambda r:r['row']):
        q=norm(r['prompt']);rid=r['row']
        if q in blocked_prompts or q in used_q:
            q_omits.append([rid,digest(q),'cross' if q in blocked_prompts else 'local']);continue
        used_q.add(q);cs=[]
        for c in r['candidates']:
            key=norm(c['text'])
            if key in blocked_answers or key in seen:
                omits.append([rid,c['id'],digest(key),'higher_priority_split' if key in blocked_answers else ['own_split',seen[key]]]);continue
            seen[key]=rid;cs.append(c)
        if cs:out.append(dict(row=rid,prompt=r['prompt'],candidates=cs))
    return out,dict(rows_excluded=q_omits,answer_slots_excluded=omits)
def counts(pairs):
    return dict(pairs=len(pairs),prompts=len({r['row'] for r in pairs}),nonshort=sum(r['nonshort'] for r in pairs),
                fraction_nonshort=pct(sum(r['nonshort'] for r in pairs),len(pairs)))
def balance(pairs):
    long=[r for r in pairs if r['nonshort']];short=[r for r in pairs if not r['nonshort']]
    # Deterministic, no labels or readouts. Round robin short pairs by prompt, uncovered prompts first.
    covered={p['row'] for p in long};by=defaultdict(list)
    for r in sorted(short,key=lambda x:x['pair_id']):by[r['row']].append(r)
    seq=sorted([(k,r['row'] in covered,r['pair_id'],r) for group in by.values() for k,r in enumerate(group)],key=lambda t:t[:3])
    k=len(long)*45//55
    return sorted(long+[t[-1] for t in seq[:k]],key=lambda r:(r['row'],r['family'],r['pair_id']))
def construct(split,rows,allslots,frame,blocked):
    fs={'train':['F1','F2','F3'],'validation':['F4']}[split]
    bank=donors(rows) if split=='train' else {}
    original_owner={norm(c['text']):r['row'] for r in rows for c in r['candidates']}
    generated_owner={};pairs=[];trace=[];summary={}
    for f in fs:
        s=Counter();sub=Counter();goodset=set()
        for row in rows:
            q=row['prompt'];rid=row['row']
            for c in row['candidates']:
                a=c['text'];s['scanned_unique_slots']+=1;attempts=[]
                for b,spec in propose(f,q,a,rid,bank):
                    s['attempts']+=1
                    v0=bool(verify(q,a,spec));v1=bool(verify(q,b,spec))
                    s['attempts_original_true']+=v0;s['attempts_modified_false']+=not v1
                    checked=v0 and not v1 and layout(f,a,b)
                    s['attempts_joint_true_false_layout']+=checked
                    key=norm(b);collision=(key in blocked or key in original_owner or key in generated_owner)
                    attempts.append(dict(spec=spec,new_sha=digest(b),positive_pass=v0,modified_fails=not v1,layout_pass=layout(f,a,b),collision=collision))
                    if not checked or collision:continue
                    pi=digest('\n'.join((str(rid),f,a,b)))
                    pairs.append(dict(pair_id=pi,family=f,split=split,row=rid,prompt=q,slot=c['id'],positive=a,negative=b,proof=spec,nonshort=len(b)>=len(a)))
                    generated_owner[key]=rid;sub[spec['kind']]+=1;goodset.add(rid);break
                if attempts:s['slots_proposed']+=1
                trace.append(dict(row=rid,slot=c['id'],family=f,attempts=attempts))
        summary[f]=dict(raw_legal_slots=allslots,frame_prompts=frame,scanned_unique_slots=s['scanned_unique_slots'],slots_proposed=s['slots_proposed'],attempts=s['attempts'],attempts_original_true=s['attempts_original_true'],attempts_modified_false=s['attempts_modified_false'],attempts_both_and_layout=s['attempts_joint_true_false_layout'],prebalance=counts([r for r in pairs if r['family']==f]),by_kind_before_balance=dict(sub))
    final=balance(pairs)
    for f in fs:
        fp=[r for r in final if r['family']==f];summary[f].update(final=counts(fp),final_prompt_coverage=pct(len({r['row'] for r in fp}),frame),
                     retained_both_verified=pct(sum(verify(r['prompt'],r['positive'],r['proof']) and not verify(r['prompt'],r['negative'],r['proof']) for r in fp),len(fp)))
    save(split+'-trials.json',trace);save(split+'-verified-before-balance.json',pairs);save(split+'-pairs.json',final)
    return final,summary

def main():
    t=time.time();check_pins()
    s1=read(S1H);h2=read(H2H);qs=assets.qa_rows();dev=s1['excluded_with_text']
    assert len(set(dev))==574 and len(s1['rows'])==len(h2['rows'])==300
    assert sum(len(r['candidates']) for r in s1['rows'])==3642
    assert s1['rebuild']['run_id']==h2['run_id'] and s1['d2_sha256']==h2['d2_sha256']
    raw,hashes=replay.load_pools(S1/'rebuild/run/data/iter1',False);assert hashes==s1['cache_hashes']
    devrows=[];invalid=[]
    for i in dev:
        r=replay.legal_row(i,qs[i],*(g[i] for g in raw))
        if r:devrows.append(r)
        else:invalid.append(i)
    del raw
    v=s1['rows'];h=h2['rows']
    assert all(qs[r['row']]==r['prompt'] for r in v+h) and len(set(dev)|{r['row'] for r in v+h})==1174
    vr,vd=isolate(v,prompts(h),answers(h))
    tr,td=isolate(devrows,prompts(h+v),answers(h+v))
    assert not(prompts(vr)&prompts(tr) or prompts(vr)&prompts(h) or prompts(tr)&prompts(h))
    assert not(answers(vr)&answers(tr) or answers(vr)&answers(h) or answers(tr)&answers(h))
    # Validation has priority. Screen against every protected original, even if it failed to make a pair.
    vp,vs=construct('validation',vr,sum(len(r['candidates']) for r in v),300,answers(h))
    tp,ts=construct('train',tr,sum(len(r['candidates']) for r in devrows),574,answers(h+v)|{norm(p['negative']) for p in vp})
    for p in (vp,tp):
        assert all(verify(r['prompt'],r['positive'],r['proof']) and not verify(r['prompt'],r['negative'],r['proof']) and layout(r['family'],r['positive'],r['negative']) for r in p)
        assert sum(r['nonshort'] for r in p)*100>=len(p)*55
    alltext=lambda p:{norm(r[c]) for r in p for c in ('positive','negative')}
    assert not(alltext(tp)&(alltext(vp)|answers(h+v)) or alltext(vp)&answers(h))
    save('isolation.json',dict(key='NFKC then remove all Unicode whitespace; case preserved',priority=['Holdout-2 all 300 protected','Stage-1','old-dev'],dev_574=dev,dev_not_retained=invalid,train=td,validation=vd,
             train_usable_rows=[r['row'] for r in tr],val_usable_rows=[r['row'] for r in vr],test_feature_read=False,feature_inputs_only=['L2(h_last)'],no_external_receipts_read=True))
    source={str(p):h for p,h in PINS.items()}
    source.update({str(S1/'rebuild/run/data/iter1'/f'1_{n}_judgement.json'):x for n,x in hashes.items()})
    for p in [Path(assets.__file__),Path(replay.__file__),assets.SNAP/'length_pairing.py',assets.SNAP/'score_validation.py',assets.QA,*sorted((OUT/'src').glob('*.py'))]:source[str(p)]=filehash(p)
    save('audit.json',dict(start_unix=t,end_unix=time.time(),input_and_source_sha256=source,qa_uncompressed_sha256=assets.QA_HASH,rule_lock=filehash(OUT/'src/damage.py'),
          legal_dev_rows=len(devrows),train=counts(tp),validation=counts(vp),families=ts|vs,coverage_min=30,coverage_pass=counts(vp)['prompts']>=30,status='STOP_COVERAGE' if counts(vp)['prompts']<30 else 'AUDIT_COVERAGE_PASS',
          alpha_fit=False,R1_accuracy=None,R1_spearman=None,R2=None,external_spend_usd=0))
    print('completed',counts(tp),counts(vp),flush=True)
if __name__=='__main__':main()
