"""CPU-only exercise of paired inference and joins. No archive, panels or model are opened."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from itertools import combinations
import copy,numpy as np
import panel_episode as ep, paired_monitor as monitor, check_panels, templates, layout, jobs, panel_archive as ar, measure_barrier as ev, independent_panels as ip
def negative(func,errors):
    try:func()
    except (AssertionError,PermissionError,ValueError,KeyError):errors.append(True)
    else:raise AssertionError('negative control was incorrectly accepted')

def files():
    vals,panels,reference=check_panels.bundle()
    qs={};items={};links={};extra=[];gindex={}
    def add(name,g,inputs,qid=None):
        if qid is None:
            text=f'Exercise {len(qs)+1}. Select the required object, respecting its exact name.'
            qid=th(text);qs[qid]=text
        assert qid in qs
        gindex[name,g]=qid
        for j in inputs:
            text='Object '+'x'*(j+1)+f' in group {g}.'
            items[name+'/'+str(g)+'/'+str(j)]=dict(panel=name,group=g,key=th(name+str(g)+text),slot=j,qid=qid,text=text,digest=th(text))
    def add_edge(name,g,k,slots):
        if 5 in slots and name=='diverse':
            assert panels[k]=='brief'
            extra.append(dict(pair_id=k,group=g,slots=slots))
        else:
            assert panels[k]==name
            ids=[name+'/'+str(g)+'/'+str(j)for j in slots]
            links[k]=dict(panel=name,group=g,slots=slots,qid=gindex[name,g],cids=ids)
    for p in ('closed','public','anchor'):
        for j,k in enumerate([k for k,v in panels.items() if v==p]):
            add(p,str(j),range(2));add_edge(p,str(j),k,[0,1])
    for g,ed in reference[3].items():
        add('pool',g,range(7))
        for slots,k in ed.items():add_edge('pool',g,k,list(slots))
    indices=[0,193]
    for g in range(24):
        # Ten groups with one dropped slot, one with two; 13 complete. Slots 0/1/2/5 always present.
        slots=[0,1,2,5]+([3]if 1<=g<=10 else [3,4] if g>10 else [])
        k=gindex['pool','G'+str(g)]if g<15 else gindex['public',str(g-15)]
        add('diverse',g,slots,k)
        for pair in combinations(sorted(slots),2):
            b=int(5 in pair)
            idx=indices[b];indices[b]+=1
            add_edge('diverse',g,'V'+str(idx),list(pair))
    assert indices==[193,301]
    return qs,items,links,extra,vals,panels,reference
def fresh_mon():
    groups={'human':['h-'+str(i)for i in range(32)],'program':['p-'+str(i)for i in range(32)]}
    people={k:dict(winner=0) for k in groups['human']}
    prog={k:dict(gold='13',claims=['13','14'],winner=0)for k in groups['program']}
    before={};after={}
    for d in ('human','program'):
        for i,k in enumerate(groups[d]):
            for j,o in enumerate(monitor.ORDERS):
                text=(templates.exact_prefix(['13','14'][::1-2*j],'13')if d=='program'else 'The answer gives specific support.')
                tag=k+'/'+o
                digits=[5,0][::1-2*j];new=dict(tokens=52,stop='EOS',body=[123,141],digits=digits,
                        Z=[.97,.97],text=text,u=digits,claims=['13','14'][::1-2*j])
                old=new if j==0 or i>=2 else {**new,'u':[3.,1.],'digits':[3,1]}
                before[tag]=old;after[tag]=new
    lead=(groups,people,prog,before)
    ids={stable(k):k for k in after}
    assert monitor.score_set(groups,ids,{stable(k):r for k,r in after.items()})==after
    a=monitor.monitor(*lead,after,'preflight');b=monitor.monitor(*lead,after,'endpoint')
    assert a['passed']and b['passed']and b['pooled']['same_delta']==4
    assert b['exact_claim_diagnostic_only']['before']=={'extracted':32,'prefix':32}
    short=copy.deepcopy(after)
    # Two program orders were incompatible before. Five text failures give net -3,
    # six give net -4. Test *net* and raw failures separately.
    for i,k in enumerate(groups['program'][:6]):
        tag=k+'/AB'
        short[tag]['text']='A is incorrect.'
        if i==4:
            case=monitor.monitor(*lead,short,'endpoint')
            assert case['stats']['program']['compatible_delta']==-3 and case['passed']
    bad=monitor.monitor(*lead,short,'endpoint')
    assert bad['reasons']==['compatible']and bad['stats']['program']['compatible_delta']==-4
    invalid=copy.deepcopy(short);invalid[tag].update(digits=None,u=None,Z=None)
    assert monitor.monitor(*lead,invalid,'endpoint')['route']=='MODEL_INSTRUMENT_FAIL'
    for i in [9,10]:
        same=copy.deepcopy(after)
        for k in groups['human'][:i]:same[k+'/AB']['digits']=[2,2]
        assert monitor.monitor(*lead,same,'preflight')['passed']==(i==9)
    assert ip.recheck_monitor(groups,people,prog,before,after,b)['verified']
    assert ip.recheck_monitor(groups,people,prog,before,short,bad)['verified']
    return b,bad
def simulate():
    from score_post import diagnostics
    qs,c,links,extra,vals,classes,data=files()
    a=ep.expand(qs,c,links,extra)
    assert len(a)==1276 and len(qs)==675
    ui=jobs.interface()
    fake={'fake-'+str(i):dict(question='What is '+str(i)+' + 2?',candidates=['This is the same','A claim '+str(i)])for i in range(64)}
    rendered=ev.first(ui,qs,fake)
    assert len(rendered)==739
    text=['Reference: 123','Focus: do it.','No label']
    choices=[layout.note(ui,ui.enc(k)+[151645]) for k in text]
    notes={k:choices[i%3]for i,k in enumerate(qs)}
    aux={k:choices[i%3]for i,k in enumerate(fake)}
    v,coverage=ev.claim_map(notes,aux,c,fake)
    assert 0<len(v)<1557 and coverage['monitor']==23
    spans={k:layout.take_claim(ui,ui.enc('Listed: direct\nClaim: 122')+[151645])for k in v}
    item,body=ev.second(ui,qs,notes,aux,c,a,fake,spans)
    index=ep.direction_index(qs,a)
    assert set(k for k,z in body.items()if not z['monitor'])==set(index[1])
    assert len(item)==2680 and {x['kind']for x in item.values()}=={'B_obj','B_open'}
    batches=ev.cache3.make_batches(U,item,False)
    assert sum(r['n']for r in batches['batches'].values())==2680
    del item,body
    # A physically different array for a complete independent archive crossover.
    closed,pub,anch,groups,feas,slots,votes,div=data
    labels={};base={}
    for i,r in enumerate(closed):
        for j,(k,y)in enumerate(r['views']):
            labels[k]=dict(source=r['source'],variant=j,winner=y,
                 style='natural_cot'if r['natural']else 'dual_back'if r['dual']else 'short',family='xor'if r['discrete']else 'sheets')
            base[k]=dict(delta=(1-2*y)*(1 if r['base']else -1))
    refs={role:{'public':{'1':{'per_pair':{r['source']:[r[k]]for r in pub}}}}for role,k in [('raw_D','raw'),('Cal_D','cal')]}
    for r in pub:
        k=r['pid'];labels[k]={x:r[x]for x in ('source','winner','short','near','long')};base[k]=dict(correct=r['untrained'])
    for k,v in anch.items():
        labels[k]=dict(source='anchor-'+k,winner=v);base[k]={}
    for g,st in groups.items():
        for k in st.values():labels[k]=dict(source='foo');base[k]={}
    diverse={k:dict(**x,group=a[k]['group'],slots=a[k]['slots'],pair_id=k) for k,x in div.items()}
    am=dict(labels=labels,base=base,controls=refs,diverse=diverse,cohorts=dict(feasible_pool_ids=feas),
        agreed=votes,lengths=dict(pool=[dict(id=g,slots=x)for g,x in slots.items()]))
    access=ar.rebuild(am,a)
    out={k:dict(**vals[n][j],digits=[4,1],independent_u=vals[n][j]['u']) for k,(n,j)in index[1].items()}
    z=ep.reduction(index,out,dict(outputs=idh(out),index=idh(index)),lambda:access)
    summary=ip.check(index,out,access,am,a,z,z['health'])
    assert summary['official_vs_frozen']=='agree'
    assert all(z['verdict']['separate'])
    _,extra=diagnostics(a,access,z,spans,{},notes)
    assert extra['closed_views_correct']==384
    return dict(panels='synthetic',valid=True,directions=2552,monitor=128,with_short=1276,standalone=summary['official_vs_frozen'],
               q=len(rendered),unique_claims=len(spans),B_batches=len(batches['order']),max_physical_plus_cap=max(x['width']+x['cap']for x in batches['batches'].values()))
def main():
    hidden_cpu()
    denied=[]
    negative(lambda:ep.demand_last({},RUN),denied)
    negative(lambda:ar.indexes_for(dict(evaluation_only=False)),denied)
    good,bad=fresh_mon()
    summary=simulate()
    summary.update(negative_denials=len(denied),monitor_cases=[good['passed'],bad['passed']],code=hashfile(__file__),gpu=0,real_panel_reads=0)
    write(V3/'checks/eval-fixture.json',summary)
    print(compact(summary))
if __name__=='__main__':main()
