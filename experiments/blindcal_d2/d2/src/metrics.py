"""Pre-output D2 estimands. Input IDs, abstentions and crossed order units are never dropped."""
from base import *
import math,re,statistics
import jobs,layout,native,solver,templates,truth
def exact(w,l):
    n=w+l
    return sum(math.comb(n,k)for k in range(w,n+1))/2**n
def diff(changes):
    v=list(changes);w=v.count(1);l=v.count(-1)
    return dict(n=len(v),gained=w,lost=l,net=w-l,one_sided=exact(w,l))
def gate_A(agree,aligned,regular,gain,loss):
    g=dict(authority=aligned>0 and 20*agree>=19*aligned,regular=regular>=21,restore=gain>loss)
    return dict(**g,passed=all(g.values()))
def gate_B(finite,kl,ratio,pre,post,intrude):
    g=dict(finite=finite,kl=kl==[0.,0.,0.],compatible=ratio>=.20,learned=post>=16 and post>pre,clean=intrude<=1)
    return dict(**g,passed=all(g.values()))
def focus(text,blk,h):
    norm=lambda x:' '.join(x.casefold().split())
    n=norm(blk.get('value')or'')
    missing=[v for v in h if not re.search(r'(?<![a-z0-9])'+re.escape(norm(v))+r'(?![a-z0-9])',n)]
    routed=(blk['eos']and blk['kind']=='Focus' and blk['reason']=='ok' and text.strip().startswith('Focus:')and len(text.strip().splitlines())==1)
    return dict(missing=missing,route=routed,kept=not missing,ok=not missing and routed)
def intrusion(text):
    return bool(re.search(r'(?i)\b(?:claims?|reference|verdict|match|mismatch)\b|\b(?:selected|listed)\s*:',text))
def unit(k,r,arm,st,scores):
    out=[]
    note=scores[jobs.qid(k)]['block']
    keyref=r['gold'] if arm=='control' else note['value'] if note['kind']=='Reference' else None
    observed=[scores[jobs.cid(y,V if st==U else C)]['claim']for y in r['candidates']] if keyref is not None else []
    vals=[o['value']for o in observed]
    good=[x==y for x,y in zip(vals,r['claims'])]
    for j in (0,1):
        key=jobs.bid(k,arm,j,st);p=scores[key]
        line=next((s.strip()for s in p['text'].splitlines()if s.strip()),'')
        m=re.fullmatch(r'Verdict: A is (match|mismatch); B is (match|mismatch)\.',line)
        declared=list(m.groups())if m else None
        should=['match' if x==keyref and x!='NONE' else 'mismatch' for x in vals[::1-2*j]]
        out.append(dict(k=key,marks=p['marks'],declared=declared,faithful=declared==should,
                exact=line==templates.exact_prefix(r['claims'][::1-2*j],r['gold']).strip()))
    def read_gap(name):
        a,b=[None if d['marks']is None else[v[name]for v in d['marks']]for d in out]
        pr=layout.pair(a,b)
        pr['correct']=native.correct(pr['gap'],r['winner'])
        pr['both_orders']=(pr['order']=='same' and pr['correct'])
        return pr
    return dict(**read_gap('u3'),digit=read_gap('digit'),u1=read_gap('u1'),orders=out,
        extraction=sum(good)==2,prefix=all(o['faithful'] for o in out),correct_claims=sum(good),
        values=vals,formatted=sum(o['formatted'] for o in observed),route='objective'if observed else 'open')
def breakdown(v):
    z=list(v.values())
    bysrc=defaultdict(list)
    for t in z:bysrc[t['source']].append(t)
    assert all(len(v)==2 for v in bysrc.values())
    h=dict(sources=len(bysrc),views=len(z))
    for arm in ['native','control']:
        p=[r[arm] for r in z]
        h[arm]=dict(both=sum(all(a[arm]['correct']for a in t)for t in bysrc.values()),
            top=sum(x['correct']for x in p),aligned=sum(x['extraction']for x in p),
            aligned_correct=sum(x['correct']and x['extraction']for x in p),
            aligned_order_correct=sum(x['both_orders']and x['extraction']for x in p),
            faithful_prefix=sum(x['prefix'] for x in p),
            extracted_slots=sum(x['correct_claims']for x in p),formatted_slots=sum(x['formatted']for x in p),
            verdict_aligned_orders=sum(d['faithful']for x in p if x['extraction']for d in x['orders']),
            verdict_fed_orders=sum(d['faithful']for x in p for d in x['orders']),
            aligned_directions=sum(native.correct(x['forward'],r['winner'])+native.correct(x['backward'],r['winner'])for r,x in zip(z,p)if x['extraction']),
            invalid=sum(x['order']=='invalid' for x in p),reversal=sum(x['order']=='opposite'for x in p),
            t1=sum(x['u1']['correct']for x in p),digit=sum(x['digit']['correct']for x in p))
    h['source_delta']=diff(int(all(a['control']['correct']for a in t))-int(all(a['native']['correct']for a in t))for t in bysrc.values())
    def changes(rows):
        return diff(int(v['control']['correct'])-int(v['native']['correct'])for v in rows)
    h['view_delta']=changes(z)
    h['wrong_reference']=changes(v for v in z if v['first']['valid_block'] and not v['first']['correct'])
    h['missing']=changes(v for v in z if not v['first']['valid_block'])
    h['noncorrect_including_missing']=changes(v for v in z if not v['first']['correct'])
    h['right_reference']=changes(v for v in z if v['first']['correct'])
    return h
def analyze(scores,stats):
    w,h,_,_=jobs.corpus()
    views={};mixed={}
    for k,t in w.items():
        row=dict(source=t['source'],family=t['family'],style=t['style'],variant=t['variant'],winner=t['winner'])
        ref=scores[jobs.qid(k)]
        row['first']=solver.assess(t['question'],ref['text'],ref['block'])
        for arm in ('native','control'):row[arm]=unit(k,t,arm,B,scores)
        if t['style']=='dual_front':row['post']=unit(k,t,'control',U,scores)
        views[k]=row
    for k,t in h.items():
        mixed[k]={}
        for name,st,ps in [('base',Q,B),('post',T,U)]:
            ref=scores[jobs.qid(k,st)]
            cand=[scores[jobs.bid(k,'human',j,ps)]for j in [0,1]]
            intruded=any(intrusion(r['text'])for r in cand)
            mixed[k][name]=dict(**focus(ref['text'],ref['block'],t['verbatim']),intrusion=intruded,hard_template=any(templates.contaminated(r['text'])for r in cand),
                       valid=sum(r['marks']is not None for r in cand))
    sub=lambda f:breakdown({k:v for k,v in views.items()if f(v)})
    out=dict(overall=breakdown(views),regular=sub(lambda r:r['style']in ['short','natural_cot']),
             families={f:sub(lambda r:r['family']==f)for f in OLD+PROXY},
             styles={s:sub(lambda r:r['style']==s)for s in STYLES},
             proxy=sub(lambda r:r['family']in PROXY))
    k=out['overall']['control'];z=out['overall']['wrong_reference']
    out['A']=gate_A(k['aligned_correct'],k['aligned'],out['regular']['control']['both'],z['gained'],z['lost'])
    cases=[r for r in views.values()if 'post'in r];assert len(cases)==24
    study={j:{k:sum(r[v][k]for r in cases)for k in ['correct','extraction','prefix','both_orders','correct_claims','formatted']}for j,v in [('base','control'),('post','post')]}
    study.update(delta=diff(int(r['post']['extraction'])-int(r['control']['extraction'])for r in cases))
    out['dual_front']=study
    out['mixed']={m:{k:sum(t[m][k]for t in mixed.values())for k in ['route','kept','ok','intrusion','valid','hard_template']}for m in ['base','post']}
    n=out['mixed']['base']['ok'];s=n+9
    out['focus']=dict(baseline_d0=9,baseline_n=16,exact=n,reference_14=n>=14,
       independent_descriptive_fisher=sum(math.comb(16,i)*math.comb(16,s-i)for i in range(n,17) if 0<=s-i<=16)/math.comb(32,s))
    out['B']=gate_B(stats['finite'],stats['initial_kl'],stats['ratio_median'],study['base']['extraction'],study['post']['extraction'],out['mixed']['post']['intrusion'])
    out['fit_scientifically_eligible']=out['A']['passed'] and out['B']['passed']
    out['route']=('FIT_AFTER_CONFIRMED_HANDOFF' if out['fit_scientifically_eligible']else 'STOP_D2_'+('A' if not out['A']['passed']else '')+('B' if not out['B']['passed']else ''))
    return out,views,mixed
