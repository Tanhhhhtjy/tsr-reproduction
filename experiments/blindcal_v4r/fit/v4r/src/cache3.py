"""Immutable atomic batches. Controller only renders a later stage from the preceding sealed output."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import jobs,layout,coordinates,templates,fit_plan
from collections import defaultdict,Counter
from itertools import chain
import math
N='neighbors'
def pre():
    h,p,g=fit_plan.population();mon=read(HROOT/'monitor.json')
    return h,p,g,mon,{**h,**{k:p[k]for k in mon['program']}}
def root(stage):return RUN/'inputs'/stage
def make_batches(stage,items,saveit=True):
    groups=defaultdict(list)
    for k,x in items.items():
        cap=24 if stage==N else 384 if stage in (Q,T)else 64 if stage in (C,V)else layout.LIMITS.get(x.get('kind'),0)
        if stage.startswith('reserve-'):cap={Q:384,C:64,B:layout.LIMITS.get(x.get('kind'),0)}[stage.split('-')[-1]]
        w=len(x['ids'])
        assert w+cap<=4096 and x['sha']==layout.signature(x['ids'],x['mask'])
        groups[cap].append((k,x))
    batches={};listing=[]
    def publish(batch,cap):
        gid=idh([stage,cap,[k for k,r in batch]])
        z=dict(stage=stage,cap=cap,items=batch)
        body=compact(z)+'\n'
        if saveit:put(root(stage)/(gid+'.json'),body,True)
        b=len(batch);p=max(len(r['ids']) for k,r in batch)
        batches[gid]=dict(n=b,keys=[k for k,r in batch],sha=th(body),cap=cap,width=p)
        listing.append((-(b*(p+cap)+cap*140),gid))
    for cap,a in groups.items():
        buf=[]
        for k,x in sorted(a,key=lambda v:(len(v[1]['ids']),stable('pack',v[0]))):
            limit=8 if stage==N else 32 if stage in (Q,C,V,T)else 24
            budget=13568 if stage==N else 21760
            if buf and (len(buf)>=limit or (len(buf)+1)*(len(x['ids'])+cap)>budget):
                publish(buf,cap);buf=[]
            buf.append((k,x))
        if buf:publish(buf,cap)
    order=[g for cost,g in sorted(listing)]
    z=dict(stage=stage,count=len(items),batches=batches,order=order,uid_count=len(set(items)),binding=DPIN,
       layout_digest=idh(sorted((k,v['sha'],v['seed']) for k,v in items.items())))
    assert sorted(chain.from_iterable(v['keys']for v in batches.values()))==sorted(items)
    if saveit:write(root(stage)/'manifest.json',z)
    return z
def inputs(stage):
    p=root(stage);manifest=read(p/'manifest.json')
    assert manifest['binding']==DPIN
    items={}
    for gid,v in manifest['batches'].items():
        z=check_frozen(p/(gid+'.json'),v['sha']);assert z['cap']==v['cap']
        assert [k for k,x in z['items']]==v['keys']
        items.update(z['items'])
    assert make_batches(stage,items,False)==manifest
    return items
def rowset(stage):
    sealed=read((V3PREV/'run' if stage==N else RUN)/'seals'/(stage+'.json'))
    return {k:v['row']for k,v in sealed['rows'].items()}
def seal(stage):
    p=root(stage);m=read(p/'manifest.json')
    index={};proof={};nb=Counter()
    for gid,b in m['batches'].items():
        g=RUN/'raw'/stage/gid
        path=g/'receipt.json'
        if not path.exists():return False
        rec=read(path)
        assert rec['stage']==stage and rec['batch']==gid and rec['input']==b['sha'] and len(rec['rows'])==b['n']and set(rec['rows'])==set(b['keys'])
        assert rec['uuid']==UIDS[rec['rank']] and rec['adapter']==(stage in (T,V,U))
        proof[gid]=hashfile(path)
        for k,y in rec['rows'].items():
            n=len(y['ids'])
            assert 0<n<=b['cap'] and all(x not in END for x in y['ids'][:-1]) and y['cap']==b['cap']
            assert y['stop']==('EOS' if y['ids'][-1]in END else 'CAP')and (n==b['cap'] or y['stop']=='EOS')
            assert k not in index and y['dtype']=='torch.bfloat16'
            f=g/(k+'.safetensors')
            assert n*304128<f.stat().st_size<n*304128+1024
            index[k]=dict(group=gid,row=y)
            nb[y['stop']]+=1
    assert len(index)==m['count']
    write(RUN/'seals'/(stage+'.json'),dict(rows=index,batches=proof,stop=nb,manifest=hashfile(p/'manifest.json')))
    return True
def start(dry=False):
    hidden_cpu()
    if not dry:assert DPIN!='UNFROZEN'
    ui=jobs.interface()
    h,p,g,m,base=pre()
    assert len(read(COLD/'near-kept.json'))==26
    q={};sizes=[];sigs=set()
    for k,y in {**h,**p}.items():
        item=jobs.render(*ui.question(y['question']));coordinates.check_blind(ui,item,y['question'],0,k)
        q[jobs.qid(k)]=item
    assert len(q)==len(set(x['sha']for x in q.values()))==2112
    # The longest legal layouts are checked without importing test inputs.
    for k,y in base.items():
        for note,vals in ((dict(kind='Focus',ids=[15]*128),None),(dict(kind='Reference',value_ids=[15]*128),[[15]*32,[16]*32])):
            items=jobs.paired(ui,k,'base',B,y['question'],y['candidates'],note,vals)
            for t,x in items:sizes.append(len(x['ids'])+layout.LIMITS.get(x.get('kind'),0))
        for text in y['candidates']:
            c=jobs.render(*ui.extract(text));coordinates.check_extract(ui,c,text);assert len(c['ids'])+64<=4096
    assert max(sizes)<=4096
    pg={k:templates.program_template(ui,k,y)for k,y in p.items()}
    assert sum(len(z['extract'])for z in pg.values())==1152
    if not dry:write(COLD/'program-teachers.json',pg)
    m2=make_batches(Q,q,saveit=not dry)
    check=dict(templates=576,c_tapes=1152,verdict_tapes=1152,natural_views=len(base),human=len(h),layout_directions=len(sizes),maximum=max(sizes),avg=sum(sizes)/len(sizes),blind_only=m2['count'],hard_sampler=0,reuse=26,batch_sizes=[len(m2['order'])],stage='CPU')
    write(CHECK/('dry-layout.json' if dry else 'initial.json'),check);print(check)
def extract(ui,base,q,phase=C):
    found={}
    for k,v in base.items():
        if q[k]['kind']=='Reference':
            for text in v['candidates']:
                kid=jobs.cid(text,phase)
                if kid in found:continue
                c=jobs.render(*ui.extract(text));coordinates.check_extract(ui,c,text)
                found[kid]=c
    return found
def pairs(ui,base,q,res,phase=C,sub=B):
    pieces={}
    for k,v in base.items():
        n=q[k];vals=None
        if n['kind']=='Reference':
            vals=[res[jobs.cid(t,phase)]['ids']for t in v['candidates']]
        for code,y in jobs.paired(ui,k,'base',sub,v['question'],v['candidates'],n,vals):
            assert code not in pieces
            pieces[code]=y
    return pieces
def complete_c():
    i=inputs(C);v=rowset(C)
    m=read(COLD/'reuse-map.json')
    bank=read(COLD/'reused-extractions.json')
    assert len(bank)==106 and not set(m)&set(i)
    for key,d in m.items():
        i[key]=bank[d]['item'];v[key]=bank[d]['row']
    assert set(v)==set(i)
    return i,v
def reserve_c(found):
    bank=read(COLD/'reused-extractions.json')
    fixed={k:s['sha']for k,s in found.items()if s['sha']in bank}
    for k,idx in fixed.items():assert found[k]==bank[idx]['item']
    new={k:r for k,r in found.items()if k not in fixed}
    write(COLD/'reuse-map.json',fixed)
    make_batches(C,new)
    return len(fixed),len(new)
def process(stage):
    prereq()
    assert stage in (Q,C,B) and seal(stage)
    if stage in (Q,C):
        ui=jobs.interface();h,p,g,m,base=pre()
        if stage==Q:
            qr=rowset(Q)
            notes={k:layout.note(ui,qr[jobs.qid(k)]['ids'])for k in {**h,**p}}
            write(COLD/'blocks.json',notes)
            family=Counter(r['family'] for k,r in p.items()if templates.q_anchor(notes[k],r['gold']))
            met=sum(family.values())>=461 and len(family)==12 and min(family.values())>=24
            write(RUN/'q-admission.json',dict(eligible=sum(family.values()),n=len(p),family=family,passed=met))
            if not met:
                write(RUN/'blocked.json',dict(code='OBJECTIVE_COVERAGE',utc=utc(),n_steps=0))
                return 'STOP_Q'
            print('reused/new',reserve_c(extract(ui,base,notes)))
            print('route',Counter(notes[k]['kind']for k in h))
        if stage==C:
            c={k:layout.take_claim(ui,v['ids'])for k,v in complete_c()[1].items()}
            write(COLD/'claims.json',c)
            make_batches(B,pairs(ui,base,read(COLD/'blocks.json'),c))
    return 'SEALED'
def advance(stage):
    import reserve
    prereq()
    if stage.startswith('reserve-'):return reserve.extra(stage)
    x=process(stage)
    if x!='SEALED':return x
    if stage==B:return reserve.opening()
    return {Q:C,C:B}[stage]
