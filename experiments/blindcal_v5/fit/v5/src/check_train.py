"""Reader for post-Fit receipts. Independent scalar and mass arithmetic, never loads torch."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from collections import Counter
from math import log1p,exp,fsum,isfinite,sqrt,isclose
import statistics
TERMS=('human','program','q_obj_kl','claim','extract','focus','compare','dialogue')
MASS=(44,16,6,3,7,4,10,10)
def pred(v,winner,is_prog):
    a,b,soft,squared,sym,u0,u1,u2,u3=v
    assert all(isfinite(t)for t in v) and min(v[5:])>=0 and max(v[5:])<=5
    assert u0-u1==a and u2-u3==b
    x=[a if not winner else -a,b if winner else -b]
    observed=[soft,squared,sym]
    expected=[fsum(log1p(exp(-t)) for t in x)/2,
        (.05*fsum(max(.3-t,0)**2 for t in x) if is_prog else 0.),
        ((a+b)**2 if abs(a+b)<=2 else 4*abs(a+b)-4)/64]
    assert all(isclose(z,y,abs_tol=2e-13)for z,y in zip(expected,observed))
    return fsum(expected)
def verify_norm(row):
    assert row['all_states_cuda'] is True and row['moment_bytes']==2*12582912*4+192*4
    gram=row['gram']
    assert len(gram)==49 and all(isfinite(v)for v in gram)
    group=([0],[1],[2,3],[4,5],[6])
    mag=lambda ii:sqrt(max(0.,fsum(gram[i*7+j]for i in ii for j in ii)))
    seven=[mag([i])for i in range(7)];five=[mag(g)for g in group];six=seven[:4]+five[3:]
    observed7=row['component_norm'];observed5=row['stream_norm']
    assert len(observed5)==5 and len(observed7)==7 and row['combined']>0 and row['clip_norm']>0
    assert all(isfinite(t)and t>=0 for t in observed5+observed7)
    for a,b in zip(observed7+observed5,seven+five,strict=True):
        assert abs(a-b)<=2e-5*sum(observed7)+1e-10
    for j,g in enumerate([five,six,seven],5):
        assert abs(row['ratio_'+str(j)]-row['combined']/max(fsum(g),1.e-30))<5.e-5
    assert isclose(row['clip_factor'],min(1.,1./(row['clip_norm']+1e-6)),abs_tol=1e-12)
    # An independent float32 norm can differ from the Gram reduction. Report, do not retune.
    return abs(row['combined']-mag(list(range(7))))/max(row['combined'],1e-30)
def coord(block,stream):
    return block[stream]if stream in ('program','q_obj_kl','human','extract')else block['program']if stream=='claim'else [block[stream]]
def check_block(block,ranks,program,people,nsolve):
    assert len(ranks)==2 and [r['rank']for r in ranks]==[0,1]
    freq={};vals=[]
    i=block['i']
    for j,row in enumerate(ranks):
        assert row['step']==i and row['signature']==idh(block) and row['stats']==ranks[0]['stats']
        assert row['uuid']==UIDS[j] and row['lease']==ranks[0]['lease']
        assert row['peak_reserved']>=row['peak_allocated']>0 and row['seconds']>=0
        tr=row['telemetry']
        required=set(tuple(a)for a in block['lane'][j])
        assert set(tr['utilities'])=={k for t,k in required if t in ('human','program')}
        for t,k in list(required):
            if t=='program':required.add(('claim',k))
        for r in tr['scalars']:
            t,k,c,y=[r[x]for x in ('term','event','coefficient','raw')]
            if t=='claim':
                assert r['sub']in ('C','verdict')
                if r['sub']=='C':t='extract'
            else:assert r['sub']is None
            assert (t,k) in required;required.remove((t,k))
            assert k in coord(block,t) and (t,k) not in freq
            freq[t,k]=1
            assert isfinite(y) and y>=-1e-12
            assert block['n_roots']==312
            count={'program':312,'claim':312,'extract':312,'q_obj_kl':nsolve}.get(t,384)
            c_expected=384*MASS[TERMS.index(t)]/(100*count*len(coord(block,t)))
            assert c==c_expected
            if t in ('human','program'):
                winner=(people if t=='human'else program)[k]['winner']
                absolute=pred(tr['utilities'][k],winner,t=='program')
                assert abs(absolute-y)<2e-13
            vals.append((t,c,c*y))
        assert not required
    assert all(len(coord(block,s))==sum(t==s for t,k in freq) for s in TERMS)
    return vals,verify_norm(ranks[0]['stats'])
def post(root):
    hidden_cpu()
    assert root.resolve()==RUN/'training'
    trainer=check_frozen(root/'trainer.json',read(RUN/'admission.json')['trainer'])
    assert len(trainer['steps'])==384
    scalar={k:[]for k in TERMS};ratios=[];dev=[];clips=0
    number=sum(bool(t['q_obj_kl'])for t in trainer['steps'])
    for i,block in enumerate(trainer['steps'],1):
        assert block['i']==i
        r=[read(root/'formal/steps'/f'{i:03d}-{rank}.json') for rank in [0,1]]
        v,m=check_block(block,r,trainer['program'],trainer['people'],number)
        ratios.append(r[0]['stats']['ratio_5']);dev.append(m)
        clips+=int(r[0]['stats']['clip_factor']<1.)
        for tag,c,s in v:scalar[tag].append((c,s))
    table={t:dict(cases=len(rows),mass=fsum(c for c,y in rows)/384,loss=fsum(y for c,y in rows)/384)
         for t,rows in scalar.items()}
    assert all(abs(table[t]['mass']-x*.01)<1e-12 for t,x in zip(TERMS,MASS))
    digests=[read(root/'formal'/f'done-{j}.json')for j in range(2)]
    assert digests[0]['last']==digests[1]['last']!=digests[0]['initial']==digests[1]['initial']
    return dict(terms=table,optimizer_steps=384,audited_receipts=768,clip_count=clips,
          max_rel_dev_from_gram=max(dev),ratio5_median=statistics.median(ratios),last=digests[0]['last'])

if __name__=='__main__':
    stats=post(RUN/'training')
    write(RUN/'independent-training.json',stats)
    print(compact(stats))
