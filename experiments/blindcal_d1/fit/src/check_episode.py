"""CPU-only exercise of paired inference and joins. No archive, panels or model are opened."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from itertools import combinations
import copy,numpy as np
import panel_episode as ep, paired_monitor as monitor, check_panels, templates, layout, assembly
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
def sample(ui,x,t):
    seq=ui.enc(t)+[151645]
    assert len(seq)<=224
    return dict(ids=seq,layout=x['sha'],seed=None,cap=256,temperature=0,stop='EOS',ref_digest=x['ref_digest'])
def logits_check(ui,errors):
    case=['Equal.\nScore A: 0\nScore B: 0','Good.\nScore B: 4\nScore A: 0','Missing.','First.\nScore A: 5\nScore B: 1',
        'A claims R; B claims K.\nReference is R; A is match; B is mismatch.\nScore A: 4\nScore B: 2',
        'Good. Score A: 5 Score B: 1']
    good=0
    for j,t in enumerate(case):
        seq=ui.enc(t)+[151645]
        vals=np.full((len(seq),152064),-100,dtype=np.float32)
        vals[:,15:21]=[0.,1.,-1.,-.1,2.,0.]
        vals[np.arange(len(seq)),seq]=9
        r=ep.read_direction(ui,dict(ids=seq,stop='EOS'),vals)
        if j in [1,2]:
            assert r['u']is None
        else:
            assert all(v>.99 for v in r['Z'])
            assert r['u']!=r['u1']
            for i,at in enumerate(r['at']):
                for tau,label in [(1,'u1'),(3,'u')]:
                    eq=np.exp(vals[at,15:21].astype('float64')/tau)
                    oracle=np.dot(np.arange(6),eq)/sum(eq)
                    assert abs(oracle-r[label][i])<1e-14
            assert r['digits']==[[0,0],None,None,[5,1],[4,2],[5,1]][j]
            good+=1
        vals[0,42]=50
        negative(lambda:ep.read_direction(ui,dict(ids=seq,stop='EOS'),vals),errors)
        del vals
    return good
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
                        Z=[.97,.97],text=text,u=digits)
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
    return b,bad
def check():
    hidden_cpu()
    q,c,edges,brief,vals,panels,truth=files()
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    fail=[]
    negative(lambda:ep.demand_last({},F/'run'),fail)
    req=ep.question_batch(ui,q)
    assert set(req)=={ep.key(ep.QK,k)for k in q}
    synthetic=['Focus: Use one label.','Work: 2*3=6\nReference: 6','misformatted']
    outputs={k:sample(ui,v,synthetic[i%3])for i,(k,v)in enumerate(req.items())}
    seal=dict(requests=assembly.name_manifest(req),responses=idh(outputs))
    negative(lambda:ep.blind_finish(ui,q,{**seal,'requests':'0'*64},outputs),fail)
    notes,report=ep.blind_finish(ui,q,seal,outputs)
    assert report['classes']=={'Focus':225,'Reference':225,'none':225}
    negative(lambda:ep.expand(q,c,edges,brief[:-1]),fail)
    bad=copy.deepcopy(c);bad[next(iter(c))]['text']+='x'
    negative(lambda:ep.expand(q,bad,edges,brief),fail)
    all_pairs=ep.expand(q,c,edges,brief)
    p,ix=ep.direction_index(q,all_pairs)
    assert p==panels
    seen=set();mx=0;count=Counter();h=hashlib.sha256()
    for k,t in ep.paired_iter(ui,q,notes,c,all_pairs):
        assert k not in seen
        pid,j=ix[k];qid=all_pairs[pid]['qid']
        assert t['ref_digest']==idh(notes[qid])
        mx=max(len(t['ids'])+224,mx)
        h.update(bytes.fromhex(t['sha']));seen.add(k);count[p[pid]]+=1
    assert seen==ix.keys()
    old=copy.deepcopy(brief);old[0]['votes']=[1,1]
    negative(lambda:ep.expand(q,c,edges,old),fail)
    score_map={k:{**vals[edge][j],'digits':[3,1]}for k,(edge,j)in ix.items()}
    index=(p,ix)
    revealed=[]
    def labels():
        revealed.append(1);return truth
    s=dict(index=idh(index),outputs=idh(score_map))
    broken=dict(score_map);del broken[next(iter(broken))]
    negative(lambda:ep.reduction(index,broken,s,labels),fail)
    negative(lambda:ep.reduction(index,broken,{**s,'outputs':idh(broken)},labels),fail)
    assert not revealed
    report2=ep.reduction(index,score_map,s,labels)
    assert revealed==[1]and report2['verdict']['separate']==[True]*4
    count_logits=logits_check(ui,fail)
    m,wrong=fresh_mon()
    classes=[]
    for good,observed,replay in [(True,m,True),(False,m,True),(True,wrong,True),(True,m,False)]:
        route=ep.final_report(good,report2,observed,replay)
        classes.append(route)
        if good:
            assert route==monitor.final_joint('REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY',observed,replay)
    assert classes==['REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY','INCOMPLETE','STOP_SCIENTIFIC','INCOMPLETE']
    result=dict(archive_reads=0,adapted_model_loaded=False,synthetic_only=True,
        measurements=dict(question_only=len(q),blind=report,both_orders_including_brief=len(seen),abstract_counts=count,sha=h.hexdigest(),
        monitor_32_plus_32=True,six_logit_domains_passed=count_logits,logit_fixture_total=6,route_controls=classes,
        max_input_plus_cap_synthetic_only=mx,negative_controls=len(fail)),
        hashes={k:hashfile(HERE_F/k)for k in ('panel_math.py','panel_episode.py','check_episode.py','check_panels.py','paired_monitor.py')})
    write(CHECK/'episode.json',result)
    print(compact(result['measurements']))
if __name__=='__main__':check()
