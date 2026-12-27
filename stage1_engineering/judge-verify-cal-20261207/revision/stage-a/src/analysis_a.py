"""Question-paired and source-paired analysis. Missing scores and ties retain their denominators."""
from pathlib import Path
import sys,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(REV/'amendment'))
from contract import pool_group,gate_a,candidate_claim
from collections import Counter,defaultdict
from scipy.stats import binomtest
import numpy as np

def summarize(xs):
    xs=[v for v in xs if v is not None]
    if not xs:return dict(n=0,min=None,mean=None,median=None,max=None,p10=None,p90=None)
    a=np.asarray(xs)
    return dict(n=len(a),min=float(a.min()),max=float(a.max()),mean=float(a.mean()),median=float(np.median(a)),p10=float(np.quantile(a,.1)),p90=float(np.quantile(a,.9)))

def paired(rows,prior='prior'):
    d=[int(x['correct'])-int(x[prior]) for x in rows]
    g=d.count(1);l=d.count(-1);n=len(d)
    rng=random.Random(20261208)
    vals=np.fromiter((sum(rng.choices(d,k=n))/n for _ in range(10000)),float,count=10000)
    two=binomtest(g,g+l,.5).pvalue if g+l else 1.
    return dict(n=n,correct=sum(x['correct'] for x in rows),prior=sum(x[prior] for x in rows),gain=g,loss=l,both=sum(x['correct'] and x[prior] for x in rows),neither=sum(not x['correct'] and not x[prior] for x in rows),mean_delta=(g-l)/n,lower_one_sided=float(np.quantile(vals,.05)),ci95=np.quantile(vals,[.025,.975]).tolist(),mcnemar_two=float(two))
def prediction(u):
    if None in u or u[0]==u[1]:return None
    return int(u[1]>u[0])
def main():
    pin=package_pin();v=read(P/'readouts.json');truth=read(P/'truth.json');verification=read(P/'verification.json')
    assert verification['readouts']==sha(P/'readouts.json')
    closed=truth['closed'];sl={d:defaultdict(list) for d in ('family','style','label_type','ordinal','variant','polarity')}
    src=defaultdict(list);view=[]
    for row in sorted(truth['views'],key=lambda r:r['id']):
        scores=[v[k]['u3'] for k in row['keys']];pred=prediction(scores);ok=pred==row['winner_slot']
        item=dict(**row,correct=ok,pred=pred,scores=scores);view.append(item);src[row['source']].append(item)
        for i,k in enumerate(row['keys']):
            f=v[k]['fields'];t=closed[k];ordinal=candidate_claim(t['target']).index
            for dim,value in [('family',row['family']),('style',row['style']),('label_type',row['label_type']),('variant',str(row['variant'])),('polarity',str(t['positive'])),('ordinal',str(ordinal))]:
                sl[dim][value].append((f,ok))
    sources=[]
    for key,vs in sorted(src.items()):
        assert sorted(x['variant'] for x in vs)==[0,1]
        sources.append(dict(id=key,prior=all(x['prior'] for x in vs),correct=all(x['correct'] for x in vs),family=vs[0]['family'],style=vs[0]['style'],label_type=vs[0]['label_type']))
    def counts(items):return dict(n=len(items),**{k:sum(f[k] for f,_ in items) for k in ('claim','claim_syntax','claim_value','claim_ordinal','check_format','expected','work','match','consistent','ordered','all3')},expected_but_unsupported=sum(f['expected'] and not f['work'] for f,_ in items),claim_incorrect_in_ranked_view=sum(not f['claim'] and ok for f,ok in items))
    metrics=counts([x for bucket in sl['style'].values() for x in bucket]);splits={}
    for d,bs in sl.items():
        splits[d]={}
        for name,it in sorted(bs.items()):
            s=counts(it)
            if d in ('family','style','label_type','variant'):
                views=[r for r in view if str(r[d])==name]
                s.update(view_correct=sum(r['correct'] for r in views),views=len(views),prior_views=sum(r['prior'] for r in views))
            if d in ('family','style','label_type'):
                subset=[r for r in sources if r[d]==name];s.update(source_correct=sum(r['correct'] for r in subset),sources=len(subset),prior_sources=sum(r['prior'] for r in subset))
            splits[d][name]=s
    health={}
    for group in ('closed','public','pool'):
        rr=[r for r in v.values() if r['group']==group]
        health[group]=dict(n=len(rr),valid=sum(r['u3'] is not None for r in rr),caps=sum(r['stop']=='CAP' for r in rr),multi=sum(len(r['hits'])>1 for r in rr),Z=summarize([r['Z'] for r in rr]),tokens=summarize([r['tokens'] for r in rr]),generated=sum(r['tokens'] for r in rr))
    stfile=ENG/'judge-direct-verifiable-20261204/private/public-strata.json';strata=read(stfile)
    public=[]
    for row in sorted(truth['public'],key=lambda r:int(r['id'].split('-')[1])):
        keys=row['keys'];u=[v[k]['u3'] for k in keys];u1=[v[k]['u1'] for k in keys];pred=prediction(u)
        witness=[v[k]['any_field'] for k in keys]
        public.append(dict(**row,correct=pred==row['winner'],pred=pred,scores=u,valid_pair=None not in u,strict=pred is not None,span=abs(u[0]-u[1]) if None not in u else None,saturated3=None not in u and min(u)>=4.99,saturated1=None not in u1 and min(u1)>=4.99,fields=witness,bin=strata[row['id']]['stratum']))
    pub={}
    for name,rows in [('all',public),('long',[r for r in public if not r['short']]),('short',[r for r in public if r['short']]),('near',[r for r in public if r['near']])]+[(b,[r for r in public if r['bin']==b]) for b in ('open','closed','mixed')]:
        pub[name]=dict(paired=paired(rows),old_D=sum(r['raw_ok'] for r in rows),cal_D=sum(r['cal_ok'] for r in rows),strict=sum(r['strict'] for r in rows),ties=sum(r['valid_pair'] and not r['strict'] for r in rows),missing=sum(not r['valid_pair'] for r in rows),both_u3_499=sum(r['saturated3'] for r in rows),both_u1_499=sum(r['saturated1'] for r in rows),span=summarize([r['span'] for r in rows]),has_field_directions=sum(sum(r['fields']) for r in rows),disagreement_by_candidate=sum(r['fields'][0]!=r['fields'][1] for r in rows))
    ws=set(truth['open_witness']);woven=[r for r in public if r['keys'][0] in ws]
    assert len(woven)==32 and {k for r in woven for k in r['keys']}==ws
    opened=dict(n=64,any=sum(v[k]['any_field'] for k in ws),split=sum(r['fields'][0]!=r['fields'][1] for r in woven))
    groups={}
    for tau in ('u1','u3'):
        gr=[]
        for row in truth['pool']:
            us=[v[z['key']][tau] for z in row['slots']]
            gr.append(dict(id=row['id'],valid=sum(x is not None for x in us),us=us,**pool_group(row['slots'],us)))
        groups[tau]=dict(n=len(gr),legal=sum(z['pair'] is not None for z in gr),span010=sum(z['wide_010'] for z in gr),span030=sum(z['wide'] for z in gr),max_overcap=sum(z['overcap'] for z in gr),min_valid=min(r['valid'] for r in gr),groups=gr)
    instruments={}
    for group,threshold in [('closed',730),('public',551),('pool',107)]:
        s=health[group];instruments[group]=dict(valid=s['valid']>=threshold,min_Z=s['valid']>0 and s['Z']['min']>=.5,mean_Z=s['valid']>0 and s['Z']['mean']>=.9)
    instruments['pool']['every_group']=groups['u3']['min_valid']>=6
    csrc=paired(sources);cview=paired(view)
    foil=[v[k]['fields']['claim'] for k,t in closed.items() if not t['positive']]
    front=[v[k]['fields']['claim'] for k,t in closed.items() if not t['positive'] and t['style']=='dual_front']
    assert len(foil)==384 and len(front)==96
    anch=read(P/'anchors/results.json')
    extra=dict(false_claim=sum(foil),front_false=sum(front),mechanical=anch['correct'],split=pub['all']['disagreement_by_candidate'],public=pub['all']['paired']['correct'],long=pub['long']['paired']['correct'],short=pub['short']['paired']['correct'])
    gates=gate_a(metrics['claim'],metrics['all3'],csrc['correct'],opened['any'],pub['all']['paired']['lower_one_sided'],pub['long']['paired']['lower_one_sided'],groups['u3']['legal'],all(all(z.values()) for z in instruments.values()),**extra)
    seal(P/'per-source.json',sources);seal(P/'per-view.json',view);seal(P/'per-question.json',public)
    seal(P/'decision.json',dict(protocol=pin,route='START_B' if all(gates.values()) else 'STOP_A',gates=gates,extra=extra,amendment=read(REV/'amendment/freeze.json'),anchor=anch,instrument_detail=instruments,closed=dict(metrics=metrics,source=csrc,view=cview,slices=splits,true_u3=summarize([v[k]['u3'] for k in closed if closed[k]['positive']]),false_u3=summarize([v[k]['u3'] for k in closed if not closed[k]['positive']])),public=pub,open_witness=opened,pool=groups,health=health,bindings=dict(strata=sha(stfile),verification=sha(P/'verification.json'),sources=sha(P/'per-source.json'),views=sha(P/'per-view.json'),questions=sha(P/'per-question.json'))))
if __name__=='__main__':main()
