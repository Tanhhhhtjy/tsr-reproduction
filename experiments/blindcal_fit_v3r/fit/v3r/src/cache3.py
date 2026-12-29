"""Immutable atomic batches. Controller only renders a later stage from the preceding sealed output."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import jobs,layout,coordinates,templates,fit_plan,neighbors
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
        cap=24 if stage==N else 256 if stage in (Q,T)else 64 if stage in (C,V)else layout.LIMITS[x['kind']]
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
def start():
    prereq()
    assert all(hashfile(HROOT/(n+'.json'))==read(F/'protocol-draft.json')['train_pins'][n+'.json'] for n in DEPS)
    ui=jobs.interface()
    h,p,g,m,base=pre()
    near,key=neighbors.sampler_inputs(ui,p)
    assert near==read(HROOT/'near-inputs.json') and key==read(HROOT/'near-index.json')
    q={};sizes=[];sigs=set()
    for k,y in {**h,**p}.items():
        item=jobs.render(*ui.question(y['question']));coordinates.check_blind(ui,item,y['question'],0,k)
        q[jobs.qid(k)]=item
    assert len(q)==len(set(x['sha']for x in q.values()))==2112
    # The longest legal layouts are checked without importing test inputs.
    for k,y in base.items():
        for note,vals in ((dict(kind='Focus',ids=[15]*128),None),(dict(kind='Reference',value_ids=[15]*128),[[15]*32,[16]*32])):
            items=jobs.paired(ui,k,'base',B,y['question'],y['candidates'],note,vals)
            for t,x in items:sizes.append(len(x['ids'])+layout.LIMITS[x['kind']])
        for text in y['candidates']:
            c=jobs.render(*ui.extract(text));coordinates.check_extract(ui,c,text);assert len(c['ids'])+64<=4096
    assert max(sizes)<=4096
    pg={k:templates.program_template(ui,k,y)for k,y in p.items()}
    assert sum(len(z['extract'])for z in pg.values())==1152
    write(COLD/'program-teachers.json',pg)
    m1=make_batches(N,near);m2=make_batches(Q,q)
    check=dict(templates=576,c_tapes=1152,verdict_tapes=1152,natural_views=len(base),human=len(h),layout_directions=len(sizes),maximum=max(sizes),avg=sum(sizes)/len(sizes),blind_only=m2['count'],hard_sampler=m1['count'],batch_sizes=[len(m1['order']),len(m2['order'])],stage='CPU')
    write(V3/'checks/initial.json',check);print(check)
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
def process(stage):
    assert seal(stage)
    if stage in (N,Q,C):
        ui=jobs.interface();h,p,g,m,base=pre()
        if stage==N:
            keep,stats=neighbors.derive(ui,p,rowset(N))
            write(COLD/'near-kept.json',keep);write(RUN/'supply.json',stats)
            print('near',stats['n_prior_to_matching'],stats['n_selected'],stats['by_kind'])
            if not stats['pass_supply']:return 'BLOCKED_NEAR_SUPPLY'
            write(COLD/'near-teachers.json',{k:templates.program_template(ui,k,y,True)for k,y in keep.items()})
        if stage==Q:
            qr=rowset(Q)
            notes={k:layout.note(ui,qr[jobs.qid(k)]['ids'])for k in {**h,**p}}
            write(COLD/'blocks.json',notes)
            make_batches(C,extract(ui,base,notes))
            print('route',Counter(notes[k]['kind']for k in h))
        if stage==C:
            c={k:layout.take_claim(ui,v['ids'])for k,v in rowset(C).items()}
            write(COLD/'claims.json',c)
            make_batches(B,pairs(ui,base,read(COLD/'blocks.json'),c))
    return 'SEALED'
if __name__=='__main__':
    if sys.argv[1]=='--initial':start()
    else:
        how=process(sys.argv[1]);print(how);sys.exit(0 if how=='SEALED'else 20)
