"""Direct cached comparisons only; gate quality interpretation on the completed M1 instrument check."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import FULL,GROUPS,LC,POST,ROOT,W,check,digest,read,save
from cache import Cache,key,payload
from score import interval
ARMS=('default','raw','lc')

def length_equal(a,b):
    return b>0 and abs(a-b)*5<=b

def copy_once(src,dest):
    blob=src.read_bytes()
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():check(dest.read_bytes()==blob,'archived receipt changed')
    else:dest.write_bytes(blob)

def main():
    health=read(W/'instrumentation.json')
    coverage=read(W/'coverage.json')
    check(health['n_orders']==316 and not coverage['missing'],'instrument check / coverage required')
    full={r['row']:r for r in read(FULL)['rows']}
    refs={};rows=[]
    with Cache((LC,POST/'phase2-eval')) as cache:
        check(cache.dbs==coverage['archive_sha256'],'published historical database changed')
        @lru_cache(maxsize=None)
        def p_first(q,a,b):
            msg=payload(q,a,b);k=key(msg);hit=cache.lookup(k,msg)
            check(hit is not None,'direct receipt missing '+k)
            prob,ref=hit
            dest=W/'receipts'/k[:2]/k
            for field,name in [('raw_request','request.json'),('raw_receipt','response.json')]:
                copy_once(ROOT/ref[field],dest/name)
            refs[k]=ref
            return k,prob
        def direct(q,a,b):
            if a.strip()==b.strip():return dict(keys=[],net=0.)
            f,p=p_first(q,a,b);r,rev=p_first(q,b,a)
            return dict(keys=[f,r],net=p-rev)
        for s in read(W/'selections.json'):
            rid=s['row'];r=full[rid];cs=r['candidates'];q=r['prompt']
            lens=[len(c['text']) for c in cs];i=s['chosen'];a=cs[i]['text']
            row=dict(**s,random_length_delta=str(len(a)-F(sum(lens),len(lens))))
            for label,j in [('default',0),('raw',s['raw']),('lc',s['lc'])]:
                b=cs[j]['text']
                row[label+'_comparison']=dict(**direct(q,a,b),delta=len(a)-len(b),equal=length_equal(len(a),len(b)),
                                             changed_slot=i!=j,changed_text=a.strip()!=b.strip())
            row['raw_vs_lc']=direct(q,cs[s['raw']]['text'],cs[s['lc']]['text'])
            rows.append(row)
    save(W/'receipts.json',dict(verified=refs,cost_new_usd=0,api_calls=0))
    save(W/'row-metrics.json',rows)
    bootstrap={}
    def summarize(rs,group):
        table={};draw_group={}
        for arm in ARMS:
            data=[r[arm+'_comparison'] for r in rs]
            table[arm]={};draw_group[arm]={}
            for name,xs in [('net',[d['net'] for d in data]),('length',[d['delta'] for d in data]),
                            ('equal_net',[d['net'] for d in data if d['equal']])]:
                table[arm][name],draw_group[arm][name]=interval(xs,1000,20261121)
            table[arm]['changed_slots']=sum(d['changed_slot'] for d in data)
        bootstrap[group]=draw_group
        mean=sum(F(r['random_length_delta']) for r in rs)/len(rs)
        return dict(n=len(rs),choices=dict(Counter(r['choice'] for r in rs)),comparisons=table,
                    random_delta_exact=str(mean),random_delta=float(mean))
    overall=summarize(rows,'overall')
    groups={g:summarize([r for r in rows if r['group']==g],g) for g in GROUPS}
    target=[r for r in rows if r['group']=='reverted_to_lc']
    def sign(x):return 'positive' if x>0 else 'negative' if x<0 else 'zero'
    counts={choice:dict(Counter(sign(r['raw_vs_lc']['net']) for r in target if r['choice']==choice))
            for choice in ('raw','lc')}
    correction=dict(n=len(target),restored_raw=sum(r['choice']=='raw' for r in target),
                    retained_lc=sum(r['choice']=='lc' for r in target),raw_minus_lc_direct_sign_by_choice=counts,
                    zero_sign_definition='exact zero of the direct bidirectional probability difference',
                    probe_minus_prior_sp=groups['reverted_to_lc']['comparisons']['lc']['net'])
    d=overall['comparisons']['default']
    criteria=dict(instrumentation=health['passed'],default_net_at_least_008=d['net']['mean']>=.08,
                  default_lower_positive=d['net']['ci95'][0]>0,default_length_within_100=abs(d['length']['mean'])<=100,
                  default_equal_nonempty=d['equal_net']['n']>0,default_equal_positive=(d['equal_net']['mean'] or 0)>0,
                  random_length_within_100=abs(F(overall['random_delta_exact']))<=100)
    save(W/'bootstrap.json',dict(draws=1000,seed=20261121,unit='prompt row',interval='percentile 95%',samples=bootstrap))
    results=dict(scope='exploratory Holdout-2 development probe',instrumentation=health['passed'],
                 interpretation=('development only' if health['passed'] else 'instrumentation-invalid; descriptive cache accounting only; quality interpretation prohibited'),
                 quality_interpretation_permitted=health['passed'],development_go=all(criteria.values()),criteria=criteria,
                 overall=overall,groups=groups,reverted43=correction,new_api_requests=0,incremental_api_usd=0,
                 referenced_direct_directions=len(refs),distinct_direct_request_ids=len({v['request_id'] for v in refs.values()}))
    save(W/'results.json',results)
    print('instrumentation',health['passed'],'go',results['development_go'],'direct directions',len(refs))

if __name__=='__main__':main()
