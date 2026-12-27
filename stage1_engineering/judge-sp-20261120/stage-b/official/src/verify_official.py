"""Separate offline implementation using source texts, raw receipts and independent bootstrap arithmetic."""
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import sqlite3
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from shared import A,B,FULL,POST,PROTOCOL,ROOT,S1,check,digest,pins,read,rel,save
import blind
O=B/'official'

def request_key(p):
    return hashlib.sha256(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def price(raw):
    u=raw['usage']
    i=u['prompt_tokens'];c=(u.get('prompt_tokens_details') or {}).get('cached_tokens',0) or 0;o=u['completion_tokens']
    check(0<=c<=i and o in (0,1) and u['total_tokens']==i+o,'usage')
    usd=(Decimal('2.50')*(i-c)+Decimal('1.25')*c+10*o)/1000000
    return usd,(i,c,o)

def scalar_match(x,y):
    return math.isclose(x,y,rel_tol=0,abs_tol=2e-13)

def interval(values,stored,draws):
    check(len(values)==stored['n'],'metric n')
    if not values:
        check(stored['ci95'] is None and stored['mean'] is None and not draws,'empty interval')
        return
    rng=random.Random(20261121)
    v=np.array(values,dtype=np.float64)
    n=len(v)
    indices=np.fromiter((int(rng.random()*n) for _ in range(1000*n)),dtype=np.int64).reshape(1000,n)
    samples=v[indices].mean(axis=1)
    check(len(draws)==1000 and np.allclose(samples,draws,rtol=0,atol=2e-12),'bootstrap sample values')
    ci=np.percentile(samples,[2.5,97.5])
    check(np.allclose(ci,stored['ci95'],atol=2e-12,rtol=0) and scalar_match(v.mean(),stored['mean']),'mean/percentile')
    return v.mean(),ci

def main():
    lock=pins()
    orders=read(B/'orders.json')
    gaps=read(B/'missing-orders.json')
    audit=read(O/'receipt-audit.json')
    refs=audit['receipts']
    results=read(O/'results.json')
    bootstrap=read(O/'bootstrap.json')
    check(set(refs)==set(orders) and len(orders)==764 and len(gaps)==104,'receipt set')
    check(bootstrap['settings']==read(PROTOCOL)['stage_C_single_confirmation']['bootstrap'],'bootstrap pin')
    p_first={}
    ids=set();completion_ids=set()
    scored=Decimal(0);empty=Decimal(0)
    tokens=[0,0,0]
    scored_new={}
    for key,order in orders.items():
        ref=refs[key]
        req,resp=ROOT/ref['raw_request'],ROOT/ref['raw_receipt']
        body=read(req)
        rr=read(resp)
        raw=rr['response']
        check(order==body and request_key(body)==key and digest(req)==ref['request_sha256'] and
              digest(resp)==ref['receipt_sha256'] and rr['http_status']==200 and
              raw['model']==body['model']=='gpt-4o-2024-08-06','raw identity')
        check(rr['request_id']==ref['request_id'] and rr['request_id'] not in ids and
              raw['id']==ref['completion_id'] and raw['id'] not in completion_ids,'duplicate receipt')
        ids.add(rr['request_id']);completion_ids.add(raw['id'])
        price_usd,usage=price(raw)
        check(usage[2]==1 and scalar_match(float(price_usd),ref['usage']['usd']),'scored usage')
        ch,=raw['choices']
        lp,=ch['logprobs']['content']
        top=lp['top_logprobs']
        check(len(top)==5 and ch['message']['content'] and not ch['message'].get('refusal'),'invalid annotation')
        weights=[math.fsum(math.exp(t['logprob']) for t in top if t['token'].strip()==label) for label in ('m','M')]
        p_first[key]=weights[0]/sum(weights)
        if key in gaps:
            check(resp.is_relative_to(O/'requests') and req.parent==resp.parent,'new receipt source')
            scored+=price_usd
            scored_new[key]=(rr['request_id'],price_usd,resp)
            tokens=[x+y for x,y in zip(tokens,usage)]
        else:
            check(not resp.is_relative_to(O),'unplanned new charge')
    paid_empty_ids=set()
    db=sqlite3.connect(f'file:{O}/annotations.sqlite?mode=ro&immutable=1',uri=True)
    attempts=list(db.execute('select id,key,state,receipt,unknown_usd_bound from attempts order by id'))
    check(set(k for _,k,_,_,_ in attempts)==set(gaps),'attempted directions')
    counts=Counter()
    for n,k,state,rid,unknown in attempts:
        check(unknown==0,'unresolved charge')
        counts[state]+=1
        folder=O/'requests'/k[:2]/k
        if state=='done':
            rid2,usd,path=scored_new[k]
            check(rid==rid2 and path==folder/f'{n}-response.json','completed attempt')
        elif state=='paid_empty_stop':
            r=read(folder/f'{n}-response.json'); raw=r['response'];ch,=raw['choices']
            cost,u=price(raw)
            check(r['request_id']==rid and rid not in ids and rid not in paid_empty_ids and r['http_status']==200
                  and raw['model']=='gpt-4o-2024-08-06' and request_key(read(folder/'request.json'))==k
                  and ch['finish_reason']=='stop' and ch['message']['content']=='' and ch['logprobs'] is None
                  and not ch['message'].get('refusal') and u[2]==0,'unscored response')
            empty+=cost;paid_empty_ids.add(rid)
            tokens=[x+y for x,y in zip(tokens,u)]
        elif state=='failed':
            err=read(folder/f'{n}-error.json')
            check(err==json.loads(rid) and err['http_status'] in (400,401,402,403,404,429),'unreconciled failure')
        else:
            raise ValueError('unclassified attempt '+state)
    spent=scored+empty
    check(counts['done']==len(gaps) and set(x['request_id'] for x in audit['unscored'])==paid_empty_ids and
          scalar_match(float(spent),audit['total_new_usd']) and scalar_match(float(spent),results['total_new_usd'])
          and spent<=5,'total official cost')
    db.close()
    table={a:{k:[] for k in ('net','delta_length','equal_length_net')} for a in ('default','raw_j1','j1_lc')}
    pairs={(p['row'],p['arm']):p for p in read(B/'comparisons.json')['rows']}
    rows=read(FULL)['rows']
    changed=Counter(); covered=set(); dr=[]
    for row in rows:
        rid=row['row'];cs=row['candidates']; lens=[len(c['text']) for c in cs]
        scores=[Fraction(e['expected']) for e in read(POST/'raw-j1'/f'{rid}.json')['entries']]
        select=[s-Fraction(lock['lambda_exact'])*max(0,l-lens[0])/1000 for s,l in zip(scores,lens)]
        i=select.index(max(select))
        a=cs[i]['text']
        dr.append(len(a)-Fraction(sum(lens),len(lens)))
        jraw=scores.index(max(scores))
        jlc=max((j for j,l in enumerate(lens) if l<=lens[0]),key=lambda j:scores[j])
        for arm,j in [('default',0),('raw_j1',jraw),('j1_lc',jlc)]:
            pair=pairs[rid,arm]
            check(cs[i]['id']==pair['selected'] and cs[j]['id']==pair['opponent'],'selector')
            b=cs[j]['text']
            delta=len(a)-len(b)
            eq=len(b)>0 and abs(delta)*5<=len(b)
            check(pair['equal_length']==eq and pair['delta_length']==delta,'structural comparison')
            if a.strip()==b.strip():
                check(pair['same_text_zero'] and pair['forward'] is None and pair['reverse'] is None,'identical text')
                net=0
            else:
                changed[arm]+=1
                keys=[]
                for left,right in [(a,b),(b,a)]:
                    body=dict(messages=blind.messages(row['prompt'],left,right),model='gpt-4o-2024-08-06',
                              temperature=1,max_tokens=1,logprobs=True,top_logprobs=5)
                    k=request_key(body)
                    check(orders[k]==body,'directional message')
                    keys.append(k);covered.add(k)
                check(keys==[pair['forward'],pair['reverse']],'direction')
                net=p_first[keys[0]]-p_first[keys[1]]
            check(scalar_match(net,results['row_net'][arm][str(rid)]),'paired value')
            table[arm]['net'].append(net);table[arm]['delta_length'].append(delta)
            if eq:table[arm]['equal_length_net'].append(net)
    check(covered==set(orders) and len(rows)==300 and len(pairs)==900,'raw comparison coverage')
    for arm,t in table.items():
        for metric,x in t.items():
            interval(x,results['metrics'][arm][metric],bootstrap['draws'][arm][metric])
    random_delta=sum(dr)/len(dr)
    check(random_delta==Fraction(read(B/'lengths.json')['delta_random']),'random length')
    d=results['metrics']['default']
    checks=dict(default_net=d['net']['mean']>=.08,default_lower=d['net']['ci95'][0]>0,
                default_equal_nonempty=bool(d['equal_length_net']['n']),default_equal_positive=d['equal_length_net']['mean']>0,
                default_length=abs(d['delta_length']['mean'])<=100,random_structural_length=abs(random_delta)<=100)
    check(checks==results['criteria'] and results['development_go']==all(checks.values()) and results['instrumentation'],'go')
    valid_files={str(path.relative_to(O)):digest(path) for path in [O/'results.json',O/'bootstrap.json',
                 O/'receipt-audit.json',O/'annotations.sqlite',O/'collection-pin.json',Path(__file__).resolve()]}
    summary=dict(verified=True,scope='Stage-B development only',holdout_rows=len(rows),paired_values=900,
                 unique_scored_directions=len(ids),unique_cached_receipts=len(ids)-len(scored_new),
                 unique_new_scored_receipts=len(scored_new),unique_new_receipts=len(scored_new)+len(paid_empty_ids),
                 empty_paid_receipts=len(paid_empty_ids),attempt_counts=dict(counts),unknown_usd='0',
                 scored_usd=str(scored),empty_usd=str(empty),actual_new_usd=str(spent),
                 new_prompt_tokens=tokens[0],new_cached_prompt_tokens=tokens[1],new_completion_tokens=tokens[2],
                 compared_bootstrap_draws=9000,bootstrap_seed=20261121,bootstrap_unit='prompt',
                 delta_random_exact=str(random_delta),delta_random=float(random_delta),changed=dict(changed),
                 development_go=all(checks.values()),gates=checks,sha256=valid_files)
    save(O/'independent-verification.json',summary)
    print(json.dumps(summary,sort_keys=True))

if __name__=='__main__':
    main()
