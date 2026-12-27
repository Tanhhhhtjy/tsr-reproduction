"""Adversarial gate and provenance fixtures on synthetic scores. No inference."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from gates import *
import handoff
assert Path(handoff.__file__).resolve()==Path(__file__).resolve().with_name('handoff.py')
from handoff import plan_refs,grade_link,sealed_parents,ref_key
def main():
    gt=read(EV/'truth.json');sources=read(EV/'sources.json');qs=read(EV/'questions.json');op=read(EV/'new-open.json')
    observed={}
    for arm in ('D',*ARMS):
        for r in gt:
            scores=[.1,.1];scores[r['slot']]=4.
            observed[arm,r['id']]=dict(scores=scores,Z=[.99,.99],route='value' if arm in ('R','NR') else None,value=r['value'])
    opens={'R':['open']*12,'NR':['open']*12}
    both=new_metrics(gt,sources,observed,opens)
    assert all(m['rank_hits']==48 and m['ascii_sub_rank']==8 for m in both.values())
    assert all(both[a]['reference_health'] for a in ('R','NR'))
    assert all(both[a]['paired']['net']==0 for a in ARMS) and select(True,True,both)=='STOP_NEW'
    lost=sorted(s['source'] for s in sources)[:6]
    for r in gt:
        if r['source'] in lost and r['variant']==1 and r['surface']=='primary':
            observed['D',r['id']]['scores']=[2,2]
    new=new_metrics(gt,sources,observed,opens)
    assert new['N']['paired']==dict(wins=6,losses=0,net=6,p=1/64)
    assert select(True,True,new)=='REGRESSION_N' and select(True,False,new)=='STOP_BASELINE_INSTRUMENT'
    # A failed reference never vanishes from the paired ranking denominators.
    u=next(r for r in gt if r['surface']=='primary')
    observed['R',u['id']]=dict(scores=[None,None],Z=[None,None],route='cap',value=None)
    new=new_metrics(gt,sources,observed,opens)
    assert new['R']['rank_hits']==47 and sum(new['R']['joint_by_family'].values())==47
    assert new['R']['failures_by_view'][u['id']]['failure']=='reference_cap'
    new=new_metrics(gt,sources,observed,{'R':['open']*11+['value'],'NR':['open']*12});assert not new['R']['reference_health']
    jobs,links=plan_refs(qs+op,'Cal-pin','NEW',['R','NR']);assert len(jobs)==124
    assert all(set(r)=={'key','question'} for r in jobs)
    parents=sealed_parents(jobs,{r['key']:digest('fixture/'+r['key']) for r in jobs})
    for uid,arm in links:
        assert len({grade_link(links,parents,uid,arm,i)['raw_parent_sha256'] for i in range(7)})==1
    sub=next(r for r in gt if r['surface']=='ascii')
    prim=next(r for r in gt if (r['surface'],r['source'],r['variant'])==('primary',sub['source'],sub['variant']))
    assert links[prim['id'],'NR']==links[sub['id'],'R'] and links[prim['id'],'R']!=links[sub['id'],'R']
    q=jobs[0]['question'];assert len({ref_key('a','NEW',True,q),ref_key('a','NEW',False,q),ref_key('b','NEW',True,q),ref_key('a','POOL',True,q)})==4
    try:sealed_parents(jobs,{})
    except ValueError:pass
    else:raise AssertionError('accepted incomplete seal')
    for filename,size in [('regression-questions',291),('questions',112),('new-open',12)]:
        rows=read(EV/(filename+'.json'));assert len(rows)==size and all(set(r)=={'question','id'} for r in rows)
    print('PASS source denominators, separate fact/order errors, Holm priority, incomplete seals, one shared parent through seven slots, raw-vs-normalized aliases, known-open and first-pass stores')
if __name__=='__main__':main()
