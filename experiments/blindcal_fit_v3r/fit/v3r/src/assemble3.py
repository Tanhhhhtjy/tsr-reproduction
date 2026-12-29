"""Unprivileged worker never sees these human votes or program keys. Use only completed cache seals."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import layout,templates,verify_work,jobs,fit_plan,neighbors,coordinates,natural_cache,cache3
from collections import Counter,defaultdict
from itertools import chain
from fractions import Fraction
class SupplyError(Exception):pass
def must(v,why):
    if not v:raise SupplyError(why)
def oriented(ui,item,record):
    ids=record['ids']
    if record['stop']!='EOS' or ids[-1]not in END:return None,'cap'
    if item['kind']=='B_open':return natural_cache.one(ui,item,record)
    c=ui.coordinates('B',ids)
    if c is None:return None,'invalid'
    a,b=c
    pre=ui.decode(ids[:a]);body=pre[:pre.rindex('Score A:')]
    if not body.strip() or any(v in ui.special for v in ids[:b]):return None,'body'
    lines=[t.strip()for t in body.strip().splitlines()if t.strip()]
    if len(lines)>2 or not re.fullmatch(r'Verdict: A is (?:match|mismatch); B is (?:match|mismatch)\.',lines[0]):return None,'bad verdict layout'
    # Human judgments are not filtered by a score, correctness of the verdict, or vote agreement.
    length=next(j for j in range(a,-1,-1)if body.startswith(ui.decode(ids[:j])))
    return dict(**templates.compact_layout(item),suffix=ids[:b],coords=list(c),length=length),'ok'
def fill(h,eligible,mon):
    missing=set(h)-set(eligible);assert set(eligible)<=set(h)
    must(len(eligible)*10>=9*len(h),'NATIVE_LT_90')
    pool=defaultdict(list);freq=Counter()
    for k in sorted(set(eligible)-set(mon),key=lambda k:stable('donor',k)):pool[bucket(h[k])].append(k)
    replace={}
    for k in sorted(missing,key=lambda k:stable('receiver',k)):
        sub=bucket(h[k]);must(pool[sub],f'NO_DONOR_{sub}')
        who=pool[sub][freq[sub]%len(pool[sub])];freq[sub]+=1
        replace[k]=who
    assert len(replace)==len(missing)
    assert Counter(bucket(h[replace.get(k,k)])for k in h)==Counter(map(bucket,h.values()))
    return replace
def assigned(h,p,g,near,solve,hr,anchor):
    blocks,m=fit_plan.assign(h,p,near,solve,g)
    assert m==read(HROOT/'monitor.json')
    chosen=fit_plan.arrange(set(anchor)-set(m['human']),'anchor')[:384]
    must(len(anchor)>=1152,'FOCUS_LT_75')
    assert len(chosen)==384
    replace=fill(h,hr,m['human'])
    real={k:hr[replace.get(k,k)]for k in h}
    cost={k:dict(h[replace.get(k,k)],pair_input=len(v['orders'][0]['ids']))for k,v in real.items()}
    for i,b in enumerate(blocks):
        b.update(focus=chosen[i],compare=chosen[i])
        b['lane']=fit_plan.placement(b,cost,p,near)
        # One independent candidate bound once per program root. Shares preserve the exact .08/.02 split.
        b['extract']=sorted({th(y)for k in b['program']for y in (p if k in p else near)[k]['candidates']})
        if b['source']:
            assert len(b['extract']) in (2,3,4)
            for i0,key in enumerate(b['extract']):b['lane'][i0%2].append(['extract',key])
    v=fit_plan.verify_schedule([{**b,'lane':[[t for t in sub if t[0]!='extract']for sub in b['lane']]}for b in blocks],h,p,near,solve,g)
    assert not set(m['human'])&{replace.get(k,k)for b in blocks[:64]for k in b['human']}
    assert not set(m['human'])&set(chosen)
    for j,b in enumerate(blocks):
        assert (not b['source'])==(not b['extract'])
    return blocks,m,v,replace,real
def check(stage):
    a=cache3.inputs(stage);z=cache3.rowset(stage)
    assert set(a)==set(z)
    for k,r in z.items():
        t=a[k];assert t['seed']==r['seed']and t['ref_digest']==r['ref_digest'] and t['sha']==r['layout']
        assert r['physical']==len(t['ids'])and r['attended']==sum(t['mask'])
        assert r['temperature']==int(stage==cache3.N)
        assert r['cap']==(24 if stage==cache3.N else jobs.capacity(stage,t))
    return a,z
def run():
    prereq()
    h,p,g,m,base=cache3.pre()
    ui=jobs.interface()
    near_in,rs=check(cache3.N)
    assert near_in==read(HROOT/'near-inputs.json')
    near,stats=neighbors.derive(ui,p,rs)
    assert near==read(COLD/'near-kept.json')and stats==read(RUN/'supply.json')
    must(stats['pass_supply'],'NEAR')
    qreq,qout=check(Q);creq,cout=check(C);breq,bout=check(B)
    notes=read(COLD/'blocks.json')
    for k,r in {**h,**p}.items():
        code=jobs.qid(k)
        assert qreq[code]==jobs.render(*ui.question(r['question']))
        assert notes[k]==layout.note(ui,qout[code]['ids'])
    assert cache3.extract(ui,base,notes)==creq
    claims={k:layout.take_claim(ui,v['ids'])for k,v in cout.items()}
    assert cache3.pairs(ui,base,notes,claims)==breq
    keep={};anchor=[];reason={}
    for k,v in h.items():
        code=jobs.qid(k)
        orders=[oriented(ui,breq[a],bout[a])for a in (jobs.bid(k,'base',j)for j in [0,1])]
        reason[k]='|'.join(x[1]for x in orders)
        if any(z[0]is None for z in orders):continue
        item=dict(key=k,winner=v['winner'],orders=[z[0]for z in orders])
        if templates.natural_focus(notes[k]):
            anchor.append(k);item['focus']=templates.sequence(qreq[code],eosfree(qout[code]['ids']))
        keep[k]=item
    solve={};proof={}
    for k,v in p.items():
        code=jobs.qid(k);ids=qout[code]['ids']
        proof[k]=verify_work.verify_trace(ui,v['question'],ids)
        if proof[k]=='ok':
            assert notes[k]['value']==v['gold']and notes[k]['kind']=='Reference'
            solve[k]=templates.sequence(qreq[code],ids)
    overview=dict(near={k:v for k,v in stats.items()if k!='per_view'},native_human=len(keep),native_open_kl=len(anchor),
        routes=Counter(notes[k]['kind']for k in h),native_by_route=Counter(notes[k]['kind']for k in keep),
        status=Counter(reason.values()),solve_CE=len(solve),work=Counter(proof.values()),verified_families=Counter(p[k]['family']for k in solve))
    write(COLD/'supply-mask.json',dict(h=reason,p=proof,eligible=list(sorted(keep)),open_kl=list(sorted(anchor))))
    write(RUN/'supply-summary.json',overview)
    must(len(solve)>0,'NO_VERIFIED_TRACE')
    bs,mon,v,donors,actual=assigned(h,p,g,near,solve,keep,anchor)
    standard=read(COLD/'program-teachers.json');numeric=read(COLD/'near-teachers.json')
    program={**standard,**numeric}
    extracts={}
    for k,x in {**p,**near}.items():
        y=program[k]
        assert y==templates.program_template(ui,k,x,k in near)
        for c in y['extract']:
            assert extracts.setdefault(c['candidate_sha'],c)==c
    for b in bs:
        assert {c['candidate_sha']for k in b['program']for c in program[k]['extract']}==set(b['extract'])
    overview.update(coverage=v,program=len(program),unique_c=len(extracts),repairs=len(donors),
                    repairs_by_corpus=Counter(h[k]['corpus']for k in donors),monitor=idh(mon))
    write(COLD/'repairs.json',donors)
    payload=dict(steps=bs,program=program,extract=extracts,people=actual,anchors={k:templates.dialogue(x)for k,x in g.items()},solves=solve)
    put(RUN/'training/trainer.json',compact(payload)+'\n',True)
    write(RUN/'admission.json',dict(trainer=hashfile(RUN/'training/trainer.json'),verified=True,stats=overview))
    print(compact(overview))
if __name__=='__main__':
    try:run()
    except SupplyError as e:
        write(RUN/'blocked.json',dict(code=str(e),utc=utc(),n_steps=0));raise
