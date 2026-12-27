"""Independent offline check of decisions, request direction, raw 4o probabilities, bootstrap and gates."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import FULL,LC,POST,PIN,ROOT,SB,SPEC,W,check,digest,read,save
import blind

def same(x,y,atol=3e-12):
    return bool(np.allclose(x,y,rtol=0,atol=atol))

def verify_interval(xs,d,boot):
    n=len(xs)
    check(n==d['n'],'interval n')
    if not n:
        check(d['mean'] is None and d['ci95'] is None and not boot,'empty interval')
        return 0
    rng=random.Random(20261121)
    a=np.array(xs)
    ix=np.fromiter((int(rng.random()*n) for _ in range(1000*n)),dtype=np.int64).reshape(1000,n)
    draws=a[ix].mean(axis=1)
    check(same(draws,boot) and same(np.percentile(draws,[2.5,97.5]),d['ci95']) and same(a.mean(),d['mean']),
          'independent bootstrap')
    return len(draws)

def main():
    check(digest(SPEC)==PIN,'protocol')
    result=read(W/'results.json');h=read(W/'instrumentation.json')
    boot=read(W/'bootstrap.json'); audit=read(W/'receipts.json')['verified']
    selection={r['row']:r for r in read(W/'selections.json')}
    rows={r['row']:r for r in read(W/'row-metrics.json')}
    prior={r['row']:r for r in read(SB/'selections.json')['rows']}
    ids=set();scores={}
    for k,ref in audit.items():
        path=W/'receipts'/k[:2]/k
        rq,rs=path/'request.json',path/'response.json'
        request=read(rq);receipt=read(rs);raw=receipt['response']
        check(digest(rq)==digest(ROOT/ref['raw_request'])==ref['request_sha256'] and
              digest(rs)==digest(ROOT/ref['raw_receipt'])==ref['receipt_sha256'],'raw receipt hash')
        data=json.dumps(request,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
        check(sha256(data).hexdigest()==k and raw['model']==request['model']=='gpt-4o-2024-08-06' and
              ref['request_id']==receipt['request_id'] and receipt['request_id'] not in ids and
              receipt['http_status']==200 and raw['usage']['completion_tokens']==1,'raw receipt identity')
        ids.add(receipt['request_id'])
        t=raw['choices'][0]['logprobs']['content'][0]['top_logprobs']
        weights=[math.fsum(math.exp(x['logprob']) for x in t if x['token'].strip()==letter) for letter in ['m','M']]
        scores[k]=weights[0]/sum(weights)
    used=set()
    def contrast(q,y,b):
        if y.strip()==b.strip():return 0.,[]
        ks=[]
        for left,right in [(y,b),(b,y)]:
            body=dict(model='gpt-4o-2024-08-06',temperature=1,max_tokens=1,top_logprobs=5,logprobs=True,
                      messages=blind.messages(q,left,right))
            k=sha256(json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            ks.append(k);used.add(k)
        return scores[ks[0]]-scores[ks[1]],ks
    values=[];mass=[];repeat=[];ties=0;correct=Counter()
    for row in read(FULL)['rows']:
        rid=row['row'];rec=rows[rid];cs=row['candidates']
        raw=read(POST/'raw-j1'/f'{rid}.json')
        slot=[c['id'] for c in cs]
        a=slot.index(raw['j1']);b=slot.index(raw['limited_j1']);sp=prior[rid]['sp']
        group='common' if a==b else ('third' if sp not in [a,b] else ('kept_raw' if sp==a else 'reverted_to_lc'))
        pick=a
        if a!=b:
            d=read(W/'readouts'/f'{rid}.json');fs=[];deltas=[]
            with np.load(W/'logits'/f'{rid}.npz',allow_pickle=False) as pack:
                for key,ch in [('ab',0),('ba',1)]:
                    logit=pack[key].astype(float)
                    v=logit[[32,33]]
                    expv=np.exp(v-logit.max())
                    z=expv.sum()/np.exp(logit-logit.max()).sum()
                    check(same(d['orders'][key]['Z'],z,1e-13),'Z')
                    mass.append(z);fs.append(expv[ch]/expv.sum());deltas.append(float(v[0]-v[1]))
                repeated=[d['orders'][k]['repeat'] is not None for k in ('ab','ba')]
                check(repeated[0]==repeated[1],'paired repeat')
                if repeated[0]:repeat.append(rid)
            tied=deltas[0]==deltas[1]
            ties+=tied
            p=sum(fs)/2
            pick=a if tied or p>.5 else b
            check(tied==d['exact_tie'] and same(p,d['p_raw']),'aggregation')
        choice='common' if a==b else 'raw' if pick==a else 'lc'
        check((a,b,pick,group,choice)==(rec['raw'],rec['lc'],rec['chosen'],rec['group'],rec['choice'])
              and pick==selection[rid]['chosen'],'row decision')
        q=row['prompt'];y=cs[pick]['text']; rr=Fraction(len(y))-Fraction(sum(len(c['text']) for c in cs),len(cs))
        check(rr==Fraction(rec['random_length_delta']),'random length')
        contrast_lc,ks=contrast(q,cs[a]['text'],cs[b]['text'])
        check(ks==rec['raw_vs_lc']['keys'] and same(contrast_lc,rec['raw_vs_lc']['net']),'direct raw vs LC')
        if group=='reverted_to_lc':correct[choice,('negative' if contrast_lc<0 else 'positive' if contrast_lc>0 else 'zero')]+=1
        unit=dict(group=group,choice=choice,r=rr)
        for k,j in [('default',0),('raw',a),('lc',b)]:
            t=cs[j]['text'];v,ks=contrast(q,y,t);diff=len(y)-len(t);eq=len(t)>0 and 5*abs(diff)<=len(t)
            expected=rec[k+'_comparison']
            check(ks==expected['keys'] and same(v,expected['net']) and expected['equal']==eq and expected['delta']==diff,
                  'direct metric')
            unit[k]=(v,diff,eq,j!=pick)
        values.append(unit)
    check(set(scores)==used and result['referenced_direct_directions']==len(used),'receipt coverage')
    check(len(repeat)==10 and repeat==h['repeat_rows'] and ties==h['ties'] and len(mass)==316 and same(min(mass),h['min_Z'])
          and same(np.mean(mass),h['mean_Z']) and same(max(mass),h['max_Z']) and sum(v<.5 for v in mass)==h['n_below_0_5'],'instrument health')
    healthy=min(mass)>=.5 and np.mean(mass)>=.9 and len(repeat)>=10
    check(bool(healthy)==h['passed']==result['quality_interpretation_permitted'],'instrument gate')
    draws=0
    for group,t in [('overall',result['overall']),*result['groups'].items()]:
        group_rows=[r for r in values if group=='overall' or group==r['group']]
        check(len(group_rows)==t['n'] and Counter(r['choice'] for r in group_rows)==t['choices'],'group choices')
        check(sum(r['r'] for r in group_rows)/len(group_rows)==Fraction(t['random_delta_exact']),'group random length')
        for k in ('raw','lc','default'):
            vs=[r[k] for r in group_rows]
            check(sum(v[3] for v in vs)==t['comparisons'][k]['changed_slots'],'changed slots')
            for m,x in [('net',[v[0] for v in vs]),('length',[v[1] for v in vs]),('equal_net',[v[0] for v in vs if v[2]])]:
                draws+=verify_interval(x,t['comparisons'][k][m],boot['samples'][group][k][m])
    for (k,sign),n in correct.items():check(result['reverted43']['raw_minus_lc_direct_sign_by_choice'][k][sign]==n,'43 group')
    c=result['overall']['comparisons']['default']
    go=healthy and c['net']['mean']>=.08 and c['net']['ci95'][0]>0 and abs(c['length']['mean'])<=100 and c['equal_net']['n']>0 and c['equal_net']['mean']>0 and abs(result['overall']['random_delta'])<=100
    check(bool(go)==result['development_go'] and result['new_api_requests']==result['incremental_api_usd']==0,'overall gate')
    ver=dict(passed=True,independent_full_vocabulary_Z=316,independent_prompt_pair_decisions=len(values),full_vocab_repeat_pairs=len(repeat),
             inspected_direct_request_ids=len(ids),independent_prompt_bootstrap_values=draws,quality_interpretation_permitted=bool(healthy),
             development_go=bool(go),results_sha256=digest(W/'results.json'),bootstrap_sha256=digest(W/'bootstrap.json'),
             instrument_sha256=digest(W/'instrumentation.json'),verification_source_sha256=digest(Path(__file__)))
    save(W/'verification.json',ver)
    print(ver)
if __name__=='__main__':main()
