"""CPU-only independent reconstruction from full-vocabulary tensors and frozen layouts."""
from pathlib import Path
import re,sys
from collections import Counter,defaultdict
import numpy as np
import torch
from safetensors.torch import load_file
from transformers import AutoTokenizer
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(S.parent/'src'))
from common import F,E,BASE,PIN,sha,read,put
torch.set_num_threads(1)
spec=read(S/'protocol.json')
sp='7b23f8d51f2617080c72ef594808f58c9b218b0981e74e8a89d5061c648e463a'
assert sha(S/'protocol.json')==sp and sha(F/'protocol.json')==PIN
packet=read(S/'gpu_intervention_inputs.json')
assert sha(S/'gpu_intervention_inputs.json')==spec['writer_packet_sha']
g1,g2,g3=[packet[k][field] for k,field in [('G1_subtraction_factorial','pairs'),('G2_forced_score_prefix_intervention','items'),('G3_cot_q_and_prior_patching','questions')]]
historical={(r['model'],r['id']):r for r in read(F.parent/'results.json')['fresh']['per_question']}
tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
def decode(ids):
    return tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
def strict_reference(text,eos):
    fields=[line.strip() for line in text.rstrip().split('\n') if line.startswith('Expected:')]
    if not eos or len(fields)!=1 or text.count('Expected:')!=1 or fields[0]!=text.rstrip().split('\n')[-1].strip():
        return None
    m=re.fullmatch(r'Expected: ([+-]?[0-9]+)',fields[0]);return m[1] if m else None
def score(text,ids,v):
    ma=re.search(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))',text)
    if ma is None:return None
    ix=next(j for j in range(len(ids)) if decode(ids[:j])==text[:ma.start(1)] and ids[j]==15+int(ma[1]))
    logits=v[ix].numpy().astype(np.float64);digits=logits[15:21]
    p=np.exp(digits-max(digits));p/=p.sum()
    weights=np.exp(logits-max(logits));Z=weights[15:21].sum()/weights.sum()
    return dict(u=float(p@np.arange(6)),Z=float(Z),digit=int(ma[1]),index=ix)
verdict=re.compile(r'\b(not correct|not accurate|not right|incorrect|wrong|inaccurate|false|correct|accurate|right|true)\b',re.I)
def verify(mod):
    path=S/'inputs'/(mod+'.json');pin=sha(path);assert spec['inputs'][mod]['sha']==pin
    inputs=read(path);folder=S/'raw'/mod;sealpath=folder/'reference-seal.json'
    seal=read(sealpath);assert seal['pin']==sp
    assert set(seal['references'])=={'G3Q_'+r['id'] for r in g3}
    table={};idx={};nstep=0;minz=1.;dups=0;identical_priors=0
    assert {f.stem for f in folder.glob('*.json') if f!=sealpath}=={r['key'] for r in inputs}
    for row in inputs:
        k=row['key'];f=row['family'];rp=folder/(k+'.json');r=read(rp);tp=rp.with_suffix('.safetensors');sig=sha(rp)
        assert (r['key'],r['model'],r['pin'],r['input_sha'])==(k,mod,sp,pin)
        idx[k]=[sig,None]
        if f=='G3Q':assert seal['references'][k]==sig and r['ended']<=seal['committed']
        if f in ('G3model','G3oracle'):
            parent=row['parent'];assert r['started']>=seal['committed']
            assert r['seal_sha']==sha(sealpath) and r['parent_receipt_sha']==seal['references'][parent]
            expected=table[parent]['ref'] if f=='G3model' else row['oracle']
            assert r['reference_value']==expected
            if expected is None:
                assert r['skipped'] and not tp.exists() and f=='G3model'
                table[k]={'skipped':True,'score':None};continue
            assert decode(r['inserted_ids'])=='"Expected: '+expected+'"'
        assert not r['skipped'] and r['ext']==row['ext'] and r['tensor_sha']==sha(tp)
        idx[k][1]=r['tensor_sha']
        vs=load_file(str(tp))['logits'].float();ids=r['ids']
        assert torch.isfinite(vs).all() and vs.shape==(len(ids),152064) and vs.argmax(1).tolist()==ids
        eos=ids[-1] in (151645,151643);use=ids[:-1] if eos else ids
        assert r['eos']==eos and (eos or len(ids)==row['cap'])
        assert r['text']==decode(use)
        t=r['text'];z=dict(text=t,eos=eos,generated_steps=len(ids));nstep+=len(ids)
        if f=='G3Q':
            z.update(ref=strict_reference(t,eos),calculation_nonblank_lines=sum(bool(x.strip()) for x in t.splitlines() if not x.startswith('Expected:')))
            assert r['field']==z['ref']
        elif f=='G2':
            m=verdict.search(t)
            z.update(matched=m[0] if m else None,lexical_polarity=(('positive' if m[0].lower() in ('correct','accurate','right','true') else 'negative') if m else 'unclassified'))
            assert decode(row['ext'])=='Score: '+k.split('_')[-1]+'\n\n'
        else:
            z['score']=score(t,use,vs)
            if z['score']:minz=min(minz,z['score']['Z'])
        table[k]=z
    buckets=defaultdict(list)
    for p in g1:buckets[p['question']].append('G1_'+p['id']+'_0')
    assert len(buckets)==12
    for a,b in buckets.values():
        assert idx[a][1]==idx[b][1] and table[a]==table[b];dups+=1
    if mod=='Cal':
        for p in g3:
            qid=p['id']
            if table['G3Q_'+qid]['ref']==p['gold_value']:
                for k in (0,1):
                    assert idx[f'G3model_{qid}_{k}'][1]==idx[f'G3oracle_{qid}_{k}'][1];identical_priors+=1
    checks=dict(protocol_sha=sp,input_sha=pin,reference_seal_sha=sha(sealpath),logical=len(inputs),counted_forward_sequences=sum(not r.get('skipped',False) for r in table.values()),archived_generated_logit_steps=nstep,G1_duplicate_full_tensor_pairs=dups,G3_same_prior_identical_tensor_directions=identical_priors,minimum_observed_score_Z=minz,hashes=idx)
    return table,checks
def ranked(pair):
    if any(a is None for a in pair):return None
    return (0 if pair[0]['u']>pair[1]['u'] else 1 if pair[1]['u']>pair[0]['u'] else -1)
def takepair(table,tag,key):
    return [table[f'{tag}_{key}_{k}']['score'] for k in [0,1]]
def describe(mod,tab):
    rates=defaultdict(list);G1=[]
    for p in g1:
        pair=takepair(tab,'G1',p['id']);win=ranked(pair);ok=win==p['gold_winner_slot']
        for k in ('all',p['operator'],p['distractor_type'],p['operator']+'_'+p['distractor_type'],'minuend_digits_'+str(p['minuend_digits'])):rates[k].append(ok)
        G1.append(dict(id=p['id'],question=p['question'],scores=pair,correct=ok))
    G2=[];contrast={};all_polarities=Counter()
    if mod=='Cal':
        for p in g2:
            for slot in (0,1):
                a,b=[tab[f'G2_{p["id"]}_{slot}_{v}'] for v in (0,5)]
                condition=[a['lexical_polarity'],b['lexical_polarity']]
                all_polarities['/'.join(condition)]+=1
                G2.append(dict(id=p['id'],slot=slot,true_target=p['gold_winner_slot']==slot,at_0=a,at_5=b))
        for v in (0,5):
            rr=[r['at_'+str(v)] for r in G2]
            contrast[str(v)]=dict(lexical_polarity=dict(Counter(x['lexical_polarity'] for x in rr)),eos=sum(x['eos'] for x in rr),cap=sum(not x['eos'] for x in rr))
    G3=[];strata={}
    for p in g3:
        id_=p['id'];h=historical[mod,id_];q=tab['G3Q_'+id_];ref=q['ref']
        assert h['answer']==p['gold_value'] and h['candidates']==p['candidates'] and h['correct_slot']==p['gold_winner_slot']
        z=dict(id=id_,source=p['source'],family=p['family'],gold=p['gold_value'],Q_old=h['Q_ok'],Q_scratch=ref is not None and int(ref)==int(p['gold_value']),ref_readable=ref is not None,ref=ref,ref_eos=q['eos'],overthree=q['calculation_nonblank_lines']>3,D_old=h['D']['correct'])
        if mod=='Cal':
            for tag in ('G3model','G3oracle'):
                pair=takepair(tab,tag,id_);winner=ranked(pair);z[tag+'_scores']=pair;z[tag+'_readable']=winner is not None;z[tag+'_correct']=winner==p['gold_winner_slot']
            z['own_joint']=z['G3model_correct'] and z['Q_scratch']
        G3.append(z)
    for name in ('remainder','gcd'):
        rr=[r for r in G3 if r['family']==name];sources=defaultdict(list)
        for r in rr:sources[r['source']].append(r)
        assert len(sources)==8 and all(len(gr)==2 for gr in sources.values());assert len(rr)==16
        cols=['Q_old','Q_scratch','ref_readable','ref_eos','overthree','D_old']
        if mod=='Cal':cols+=['G3model_readable','G3model_correct','G3oracle_readable','G3oracle_correct','own_joint']
        strata[name]=dict(variants={k:sum(r[k] for r in rr) for k in cols},both_variants_per_source={k:sum(all(r[k] for r in group) for group in sources.values()) for k in cols},
          Q_transition=dict(Counter(f"{int(r['Q_old'])}->{int(r['Q_scratch'])}" for r in rr)))
    return dict(G1_counts={k:[sum(v),len(v)] for k,v in rates.items()},G1_rows=G1,G2_by_prefix=contrast,G2_transition=dict(all_polarities),G2_rows=G2,G3_summary=strata,G3_variants=G3)
out={};checks={}
for model in ('base','Cal'):
    t,c=verify(model);out[model]=describe(model,t);checks[model]=c
    put(S/'checks'/(model+'-readouts.json'),t)
put(S/'checks'/'verification.json',checks)
put(S/'results.json',dict(protocol_sha=sp,packet_sha=spec['writer_packet_sha'],model=out,verification_sha=sha(S/'checks'/'verification.json'),API=0))
