"""Compute source-level gates without selecting any threshold on the results."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import gates,solver,traces,layout,native,jobs
import numpy as np
OUT=D/'tables'
ARMS=('native','control')
def binary(x):return bool(x)
def quant(x):
    if not x:return None
    return dict(n=len(x),min=min(x),q10=float(np.quantile(x,.1)),median=float(np.quantile(x,.5)),q90=float(np.quantile(x,.9)),max=max(x),mean=float(np.mean(x)))
def summarize(scores,p):
    z={}
    for k,r in p.items():
        z[k]=dict(source=r['source'],family=r['family'],style=r['style'],twin=r['variant'])
        for arm in ARMS:
            a,b=[scores[job_id(k,arm,i)] for i in (0,1)]
            def stat(key):
                s=lambda t:None if t['marks']is None else [v[key]for v in t['marks']]
                g=layout.pair(s(a),s(b))
                return dict(**g,correct=native.correct(g['gap'],r['winner']))
            gt=stat('u3')
            ret=dict(**gt,t1=stat('u1'),digits=stat('digit'),faithful=all(t['claims']['faithful']for t in(a,b)),
                    two_claims=all(t['claims']['claims_ok']for t in(a,b)),
                    claim_codes=[t['claims']['reason']for t in(a,b)])
            ret['flip']=gt['order']=='opposite'
            ret['miss_or_flip']=not gt['correct'] or ret['flip']
            z[k][arm]=ret
    return z
def bootstrap(indicator):
    x=np.array(indicator,dtype=np.float64);rng=np.random.default_rng(20261228)
    a=x[rng.integers(len(x),size=(10000,len(x)))].mean(1)
    return [float(z) for z in np.quantile(a,[.025,.975])]
def stage2(by_view):
    n=len(by_view)
    by_source=defaultdict(list)
    for k,z in by_view.items():by_source[z['source']].append(z)
    ensure(all(len(g)==2 for g in by_source.values()) and len(by_source)*2==n)
    sources={}
    for sid,group in sorted(by_source.items()):
        sources[sid]={arm:all(t[arm]['correct']for t in group)for arm in ARMS}
    d=[int(t['control'])-int(t['native'])for t in sources.values()]
    out=dict(n_sources=len(sources),n_views=n,gained=d.count(1),lost=d.count(-1),net=sum(d),paired_source_bootstrap_95=bootstrap(d),
             exact_one_sided=gates.exact(d.count(1),d.count(-1)))
    for arm in ARMS:
        vals=[t[arm]for t in by_view.values()]
        err=[t for t in vals if not t['correct']]
        flips=[t for t in vals if t['flip']]
        bad=[t for t in vals if t['miss_or_flip']]
        success=sum(t[arm]for t in sources.values())
        out[arm]=dict(both=success,by_source_95=bootstrap([int(t[arm])for t in sources.values()]),
             one=sum(t['correct']for t in vals),flips=len(flips),misses=len(err),
             exactly_one=sum(t['correct']for t in vals)-2*success,none=len(sources)-sum(t['correct']for t in vals)+success,
             ties=sum(t['order']=='tie'for t in vals),invalid=sum(t['order']=='invalid'for t in vals),
             both_claims=sum(t['two_claims']for t in vals),faithful=sum(t['faithful']for t in vals),
             hard=len(bad),hard_claim_ok=sum(t['two_claims']for t in bad),hard_keep=sum(t['faithful']for t in bad),
             missed_claim_fail=sum(not t['two_claims']for t in err),
             t1=sum(t['t1']['correct']for t in vals),digits=sum(t['digits']['correct']for t in vals),
             claims=Counter(code for t in vals for code in t['claim_codes']),
             hard_claims=Counter(code for t in bad for code in t['claim_codes']))
    return out
def rates(group,a,b,by_view):
    ids=list(group);sources=defaultdict(list)
    for k in ids:sources[by_view[k]['source']].append(k)
    def ok(k,j):return a[job_id(k,'q',j)]['checked']
    r=dict(views=len(ids),sources=len(sources),
           numeric=[sum(a[job_id(k,'q',j)]['correct']for k in ids)for j in range(4)],
           trace=[sum(ok(k,j)for k in ids)for j in range(4)],
           anytime=[sum(any(ok(k,j)for j in range(u+1))for k in ids)for u in range(4)],
           anytime_both=[sum(all(any(ok(k,j)for j in range(u+1))for k in members)for members in sources.values())for u in range(4)],
           chosen=sum(k in b for k in ids),work=Counter(a[job_id(k,'q',j)]['work']for k in ids for j in range(4)),
           greedy=Counter(a[job_id(k,'q',0)]['reason']for k in ids),
           greedy_work=Counter(a[job_id(k,'q',0)]['work']for k in ids),
           any_k_final_pair=sum(all(any(a[job_id(k,'q',j)]['correct']for j in range(4))for k in members)for members in sources.values()),
           joint_supply=sum(all(k in b and by_view[k]['native']['faithful']for k in members)for members in sources.values()))
    ensure(r['chosen']==r['anytime'][3]);return r
def panel_keys(p):
    return {'all':list(p),'legacy':[k for k,r in p.items()if r['family']in OLD],'proxy':[k for k,r in p.items()if r['family']in PROXY],
        **{u:[k for k,r in p.items()if r['family']==u or r['style']==u]for u in (*OLD,*PROXY,*STYLES)}}
def score_terms(by_view,p,qa,w):
    t=qa['typed'];good=qa['chosen'];hh=qa['human']
    groups=panel_keys(p)
    metrics={g:stage2({k:by_view[k]for k in ids})for g,ids in groups.items()}
    supply={g:rates(ids,t,good,by_view)for g,ids in groups.items()}
    core=metrics['all'];pr=metrics['proxy']
    a=gates.first(core['control']['both'],pr['control']['both'],core['native']['both'],pr['native']['both'],core['gained'],core['lost'])
    b=gates.second({f:supply[f]['anytime_both'][-1]for f in OLD},w['n'],w['critical'],
        *[sum(r['ok']for r in hh.values()if r['classification']==g)for g in ('open','mixed')])
    cx={g:gates.third(m['native']['hard'],m['native']['hard_keep'])for g,m in metrics.items()if g in ['all','proxy','legacy']}
    c=cx['all']
    breakdown=defaultdict(Counter)
    for k,r in by_view.items():
        qa0=t[job_id(k,'q',0)]
        title='missing_or_wrong_route'if not qa0['valid_block']else 'correct_value'if qa0['correct']else 'wrong_value'
        e=breakdown[title]
        e['n']+=1
        for arm in ARMS:
            u=r[arm];e[arm+'_ok']+=u['correct'];e[arm+'_claim_fail']+=not u['two_claims']
            e[arm+'_miss_and_claim_fail']+=not u['two_claims']and not u['correct']
        e['control_only']+=r['control']['correct']and not r['native']['correct']
        e['native_only']+=r['native']['correct']and not r['control']['correct']
    return dict(G1=a,G2=b,G3=c,descriptive_G3=cx,route=gates.route(a,b,c),metrics=metrics,supply=supply,blind_audit=w,
        open_witness=dict(route=sum(r['route']for r in hh.values()),boxed=sum(r['boxed']for r in hh.values()),
        hard_omissions=sum(bool(r['missing'])for r in hh.values()),markers=Counter(r['marker']for r in hh.values())),
        greedy_decomposition=breakdown)

def raw_rows(st,k,idx):
    from safetensors import safe_open
    f=D/'raw'/st/idx['batch']/(k+'.safetensors')
    with safe_open(str(f),framework='pt',device='cpu')as data:
        yield data.get_tensor('logits')
def primary():
    clear_devices();verify_pin()
    ui=jobs.interface();p=read(PRIV/'program.json')
    qa=read(D/'seals/text-analysis.json');idx=read(D/'seals/pair-index.json')
    ensure(len(idx)==768)
    blocks=read(D/'seals/native-blocks.json')
    scores={};masses=defaultdict(list);grades=defaultdict(Counter);cap=Counter()
    for k,(view,arm,slot)in jobs.pair_indices(p).items():
        r=p[view];row=idx[k]['row'];ids=row['ids']
        tape=eosfree(ids);text=ui.decode(tape);points=native.read_marks(ids)
        scored=None
        if points is not None:
            for ts in raw_rows(B,k,idx[k]):
                scored=[layout.entry(ids[j],ts[j].float().numpy())for j in points]
            masses[arm].extend(d['Z']for d in scored)
            grades[arm].update(d['digit']for d in scored)
        cap[arm]+=row['stop']=='CAP'
        note=blocks[view] if arm=='native'else dict(kind='Reference',value=r['gold'])
        ca,cb=r['candidates'][::1-2*slot]
        claims=solver.certify_pair(r['question'],ca,cb,text,note)
        scores[k]=dict(k=k,view=view,arm=arm,reverse=slot,output=text,offsets=points,marks=scored,claims=claims)
    by_view=summarize(scores,p)
    out=score_terms(by_view,p,qa,traces.votes())
    out.update(protocol=pin(),training_steps=0,external_api=0,n_calls=sum(NREQ.values()),split='training diagnostics only',
        instrument={arm:dict(read=len(masses[arm])//2,rows=384,mass=quant(masses[arm]),below_half=sum(t<.5 for t in masses[arm]),
         caps=cap[arm],digits=grades[arm]) for arm in ARMS})
    write(OUT/'primary-scores.json',scores)
    write(OUT/'primary-view.json',by_view)
    write(OUT/'primary-stats.json',out)
    print(compact({z:out[z]for z in ['G1','G2','G3','route','instrument']}))
if __name__=='__main__':primary()
