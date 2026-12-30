"""Immutable route from a sealed cache index to 384 blocks. No model scores select an event."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from fractions import Fraction
from itertools import chain
import math
N=384
NOMINAL=(44,16,6,10,4,10,10)
STREAMS=('human','program','q_obj_kl','claim','focus','compare','dialogue')
def population():
    h=check_frozen(HROOT/'people.json',read(CHECK/'people.json')['sha256'])
    p=check_frozen(HROOT/'program.json',read(CHECK/'program-extended.json')['full'])
    a=check_frozen(D1/'private/general.json',read(D1/'protocol.json')['inputs']['private/general.json'])
    assert (len(h),len(p),len(a))==(1536,624,24)
    return h,p,a
def arrange(m,tag):
    return sorted(m,key=lambda k:stable(tag,k))
def interleave(keys,m,tag):
    keys=arrange(keys,tag)
    assert len(keys)<=m
    rows=[[] for _ in range(m)]
    for i,k in enumerate(keys):rows[(i*m)//len(keys)].append(k)
    return rows
def assign(human,program,neighbors,solves,dialogues):
    assert Counter(v['corpus']for v in human.values())=={'HS2':3*N,'HS3':N}
    assert 16<=len(neighbors)<=72 and not set(neighbors)&program.keys() and len(dialogues)==24
    assert set(solves)<=set(program) and solves
    from strata import validate
    validate(human)
    hs2=arrange((k for k,v in human.items()if v['corpus']=='HS2'),'hs2')
    hs3=arrange((k for k,v in human.items()if v['corpus']=='HS3'),'hs3')
    pg=defaultdict(list);ce=defaultdict(list)
    for k,r in program.items():
        pg[r['source']].append(k)
        if k in solves:ce[r['source']].append(k)
    n_roots=len(pg)
    assert n_roots==312 and all(len(v)==2 for v in pg.values())
    assert len({z['source']for z in neighbors.values()})==len(neighbors)
    for k,r in neighbors.items():
        assert r['parent_view']in pg[r['source']]and r['question']==program[r['parent_view']]['question']
        pg[r['source']].append(k)
    assert len(pg)==n_roots
    # A single pair appears in two orders in one micro-batch. Twins never straddle optimizer steps.
    steps=interleave(pg,N,'roots')
    # Preserve the v4r 64-pair witness and its exclusion from the first 64 updates.
    # Exchange two whole nonempty slots only when the new root count would move a monitor too early.
    pinned=check_frozen(F/'v4r/private/monitor.json','8171cf3d12bf1b465af7d8967c58e78378c4f9c7b71e2c0aa1ae58f8ea6a4cb5')
    reserved={program[k]['source'] for k in pinned['program']}
    for early,slot in enumerate(steps[:64]):
        if slot and slot[0] in reserved:
            later=next(j for j in range(64,N)if steps[j] and steps[j][0]not in reserved)
            steps[early],steps[later]=steps[later],steps[early]
    assert {s[0] for s in steps[:64] if s}.isdisjoint(reserved)
    blocks=[];gd=arrange(dialogues,'dialogue')
    for i,sources in enumerate(steps):
        g=sources[0]if sources else None
        blocks.append(dict(i=i+1,n_roots=n_roots,source=g,human=hs2[3*i:3*i+3]+[hs3[i]],dialogue=gd[i%len(gd)],
                         program=arrange(pg.get(g,[]),'program-in-root'),q_obj_kl=arrange(ce.get(g,[]),'q_obj_kl-in-root')))
    # Pre/post diagnostic sample from training, fixed by hash without looking at labels or generated scores.
    # Never present in the first 64 micro updates, nor on an open anchor. One program variant per root.
    hmon=arrange([k for b in blocks[64:]for k in b['human']],'hold-human')[:32]
    pm=pinned
    pmon=pm['program']
    assert pm['human']==hmon and all(k in program for k in pmon)
    assert len({program[k]['source'] for k in pmon})==32
    compare=arrange([k for k in hs2+hs3 if k not in set(hmon)],'anchor')[:N]
    for i,b in enumerate(blocks):
        b.update(focus=compare[i],compare=compare[i],compare_order=i%2)
    # No anchor is in the monitor. Dialogue targets are independent archived general-generation anchors.
    monitor={'human':hmon,'program':pmon}
    hused=set(chain(*(b['human']for b in blocks[:64])))|set(compare)
    pused=set(chain(*(b['program']for b in blocks[:64])))
    assert not hused.intersection(hmon)and not pused.intersection(pmon)
    assert len(set(hmon))==len(set(pmon))==32
    for b in blocks:
        b['weights']=list(map(float,coefficients(b,len(ce))))
        b['lane']=placement(b,human,program,neighbors)
    verify_schedule(blocks,human,program,neighbors,solves,dialogues)
    return blocks,monitor
def coefficients(b,ns):
    """Per-event coefficients, not shares of a variable-size mini-batch.
    Groups: exactly 4 human pairs, 0/1 program roots, 0/1 roots with one or more valid Q anchors.
    KL anchors are one sequence per block for each of the other three separate terms.
    """
    scale=lambda ix,n:Fraction(N*NOMINAL[ix],100*n)if n else Fraction(0)
    n_roots=b['n_roots']
    p=len(b['program'])
    c=len(b['q_obj_kl'])
    return (scale(0,4*N),scale(1,n_roots*p),scale(2,ns*c),scale(3,n_roots*p),scale(4,N),scale(5,N),scale(6,N))
def placement(b,h,prog,near):
    """Greedy CPU scheduling at data-preparation time. Card assignment cannot affect the loss coefficients."""
    work=[]
    def push(stream,key,cost):
        work.append((-int(cost),stable('cost-tie',b['i'],stream,key),stream,key))
    for k in b['human']:push('human',k,2*(h[k]['pair_input']+128))
    for k in b['program']:push('program',k,3*1680)
    for k in b['q_obj_kl']:push('q_obj_kl',k,540)
    push('focus',b['focus'],1.4*(h[b['focus']]['blind_input']+128))
    push('compare',b['compare'],1.4*(h[b['compare']]['pair_input']+128))
    push('dialogue',b['dialogue'],1024)
    tasks=[[],[]];cost=[0,0]
    for neg,tie,stream,key in sorted(work):
        j=int(cost[1]<cost[0]);tasks[j].append([stream,key])
        cost[j]-=neg
    return tasks
def verify_schedule(blocks,h,p,near,c,d):
    assert [b['i']for b in blocks]==list(range(1,N+1))
    events=Counter()
    integ=[Fraction(0)for _ in range(7)]
    seen={t:Counter()for t in STREAMS}
    nz=sum(bool(b['q_obj_kl'])for b in blocks)
    assert sum(bool(b['program'])for b in blocks)==312 and sum(not b['program']for b in blocks)==72
    for b in blocks:
        assert b['n_roots']==312
        assert Counter(h[k]['corpus']for k in b['human'])=={'HS2':3,'HS3':1}
        s=b['source']
        if s:
            assert len(b['program'])in (2,3)
            assert {p[k]['variant'] for k in b['program'] if k in p}=={0,1}
            for k in b['program']:assert (p[k]if k in p else near[k])['source']==s
            assert set(b['q_obj_kl'])==set(b['program']).intersection(c)
        else:assert not b['program'] and not b['q_obj_kl']
        assert len(b['lane'])==2 and all(b['lane'])
        out=[tuple(u)for x in b['lane']for u in x]
        expected=[(tag,v)for tag in ['human','program','q_obj_kl']for v in b[tag]]+[(tag,b[tag]) for tag in ['dialogue','focus','compare']]
        assert sorted(out)==sorted(expected)
        mult=[4,len(b['program']),len(b['q_obj_kl']),len(b['program']),1,1,1]
        for i,t in enumerate(STREAMS):
            f=coefficients(b,nz)[i]
            assert float(f)==b['weights'][i]
            integ[i]+=mult[i]*f
            events[t]+=mult[i]
            k='program'if t=='claim'else t
            seen[t].update(b[k]if k in ('human','program','q_obj_kl')else [b[k]])
    assert [z/N for z in integ]==[Fraction(m,100)for m in NOMINAL]
    for t,expected in [('human',h),('program',{**p,**near}),('q_obj_kl',c),('claim',{**p,**near})]:
        assert seen[t]==Counter(expected.keys())
    assert len(seen['focus'])==len(seen['compare'])==N
    assert seen['dialogue']==Counter({k:16 for k in d})
    assert sum(b['compare_order']for b in blocks)==N//2
    return dict(steps=N,events=events,paired_roots=sum(bool(b['program'])for b in blocks),
                nonempty_solve_roots=nz,shares={t:str(v/N)for t,v in zip(STREAMS,integ)},
                anchors=len(seen['focus']),all_views_once=True,drop_failed_predictions=False)
