"""Offline post-collection entry point. Requires the complete, closed local official ledger."""
import math
import random
import sys
from pathlib import Path
from statistics import mean
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import ARMS,B,FULL,FULL_SHA,PROTOCOL,check,digest,pins,read,rel,save
from cache import ARCHIVES,MODEL,Cache,billing,key
from plan import make_pairs

def interval(xs,draws,seed):
    if not xs:
        return dict(n=0,mean=None,ci95=None),[]
    rng=random.Random(seed)
    samples=[math.fsum(rng.choices(xs,k=len(xs)))/len(xs) for _ in range(draws)]
    ordered=sorted(samples)
    def quantile(p):
        h=(draws-1)*p
        i=int(h)
        return ordered[i]+(h-i)*(ordered[min(i+1,draws-1)]-ordered[i])
    return dict(n=len(xs),mean=mean(xs),ci95=[quantile(.025),quantile(.975)]),samples

def summarize(pairs,probabilities,random_delta,draws,seed):
    tables,boot,per_row={},{},{}
    rows=[x['row'] for x in pairs if x['arm']=='default']
    check(rows and len(set(rows))==len(rows) and len(pairs)==len(rows)*len(ARMS),'row units')
    for arm in ARMS:
        arm_pairs=[p for p in pairs if p['arm']==arm]
        check([p['row'] for p in arm_pairs]==rows,'unpaired prompt sequence')
        values=[]
        equal=[]
        for p in arm_pairs:
            f,r=p['forward'],p['reverse']
            if p['same_text_zero']:
                check(f is None and r is None,'same-text order')
                net=0.
            else:
                check(f!=r and f in probabilities and r in probabilities,'missing directional receipt')
                net=probabilities[f]-probabilities[r]
                check(-1<=net<=1,'invalid directional net')
            values.append(net)
            if p['equal_length']:
                equal.append(net)
        tables[arm]={}
        boot[arm]={}
        for kind,xs in [('net',values),('equal_length_net',equal),('delta_length',[p['delta_length'] for p in arm_pairs])]:
            tables[arm][kind],boot[arm][kind]=interval(xs,draws,seed)
        per_row[arm]=dict(zip(rows,values))
    d=tables['default']
    flags=dict(default_net=d['net']['mean']>=.08,default_lower=d['net']['ci95'][0]>0,
               default_length=abs(d['delta_length']['mean'])<=100,random_structural_length=abs(random_delta)<=100,
               default_equal_nonempty=d['equal_length_net']['n']>0,
               default_equal_positive=(d['equal_length_net']['mean'] or 0)>0)
    return dict(metrics=tables,criteria=flags,development_go=all(flags.values()),row_net=per_row),boot

def extra_charges(db,official,orders,request_ids):
    """Reconcile non-scoring attempts; reject unknown charges and unplanned orders."""
    expenses=[]
    paid=set()
    for aid,k,state,receipt,bound in db.execute('select id,key,state,receipt,unknown_usd_bound from attempts'):
        check(k in orders and bound==0,'unplanned order or unresolved charge')
        if state=='done':
            continue
        folder=official/'requests'/k[:2]/k
        if state=='failed':
            error=read(folder/f'{aid}-error.json')
            import json
            check(error==json.loads(receipt) and error.get('http_status') in (400,401,402,403,404,429),
                  'failed request without non-billable evidence')
            continue
        check(state=='paid_empty_stop','unknown terminal state '+str(state))
        check(key(read(folder/'request.json'))==k,'unscored request key')
        r=read(folder/f'{aid}-response.json')
        raw=r['response']
        choice,=raw['choices']
        i,c,o,billed=billing(raw)
        check(r['http_status']==200 and receipt==r['request_id'] and receipt and receipt not in request_ids
              and raw['model']==MODEL and choice['finish_reason']=='stop' and choice['message']['content']==''
              and not choice['message'].get('refusal') and choice['logprobs'] is None and o==0,'unscored raw receipt')
        ledger=db.execute('select key,request_id,model,input,cached,output,usd from unscored_paid where attempt=?',(aid,)).fetchone()
        check(ledger is not None and ledger[:6]==(k,receipt,MODEL,i,c,o)
              and math.isclose(ledger[6],billed,rel_tol=0,abs_tol=1e-12),'unscored ledger mismatch')
        paid.add(aid)
        request_ids.add(receipt)
        expenses.append(dict(key=k,attempt=aid,request_id=receipt,usd=billed))
    if db.execute("select 1 from sqlite_master where type='table' and name='unscored_paid'").fetchone():
        check({r[0] for r in db.execute('select attempt from unscored_paid')}==paid,'unmatched billed empty receipt')
    return expenses

def main():
    pins()
    protocol=read(PROTOCOL)
    official=B/'official'
    check((official/'annotations.sqlite').is_file(),'Stage-B official ledger required; incomplete receipts')
    index=read(B/'evidence-index.json')
    check(all(digest(B/name)==sha for name,sha in index['sha256'].items()),'owner-review evidence changed')
    budget=read(B/'budget.json')
    check(budget['within_cap'] and all(digest(B/k)==v for k,v in budget['files'].items()),'frozen budget/pairs')
    sel=read(B/'selections.json')
    check(digest(FULL)==FULL_SHA and digest(B/'selection-inputs.json')==sel['inputs_sha256'],'frozen pool and scores')
    pairs,orders=make_pairs(sel['rows'],read(FULL)['rows'])
    check(pairs==read(B/'comparisons.json')['rows'] and orders==read(B/'orders.json'),'directional plan changed')
    old=read(B/'cache-hits.json')
    missing=read(B/'missing-orders.json')
    check(set(old['receipts']).isdisjoint(missing) and set(old['receipts'])|set(missing)==set(orders),'order partition')
    probs,receipts={},{}
    with Cache((*ARCHIVES,official)) as cache:
        check(all(cache.dbs[n]==v for n,v in old['databases'].items()),'historical ledger changed')
        _,db=cache.sources[-1]
        check({r[0] for r in db.execute('select key from req')}==set(missing),'official must cover exactly frozen missing orders')
        for k,p in orders.items():
            item=cache.lookup(k,p)
            check(item is not None,'incomplete annotations '+k)
            probs[k],receipts[k]=item
            if k in old['receipts']:
                check(receipts[k]==old['receipts'][k],'old receipt changed '+k)
            else:
                check(receipts[k]['source']==rel(official),'missing new official receipt '+k)
        extras=extra_charges(db,official,missing,set(cache.ids))
        scored=math.fsum(receipts[k]['usage']['usd'] for k in missing)
        ledger=db.execute("select coalesce(sum(usd),0) from req where status='done'").fetchone()[0]
        check(math.isclose(scored,ledger,rel_tol=0,abs_tol=1e-9),'scored total')
    usd=scored+math.fsum(x['usd'] for x in extras)
    check(usd<=budget['cap_usd'],'actual new expense exceeds approved cap')
    settings=protocol['stage_C_single_confirmation']['bootstrap']
    summary,bootstrap=summarize(pairs,probs,read(B/'lengths.json')['delta_random_decimal'],settings['draws'],settings['seed'])
    save(official/'bootstrap.json',dict(settings=settings,draws=bootstrap))
    save(official/'receipt-audit.json',dict(receipts=receipts,unscored=extras,scored_usd=scored,total_new_usd=usd))
    save(official/'results.json',dict(stage='B',interpretation='development only',instrumentation=True,
                                      total_new_usd=usd,usd_cap=budget['cap_usd'],**summary))

if __name__=='__main__':
    main()
