"""Portable verifier. Reads only this bundle. No original cluster or GPU dependencies."""
from pathlib import Path
from collections import Counter
import random,hashlib,itertools,json,sys,math
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import intervals,recount,gates
assert __debug__, 'Enable assertions'
root=Path(__file__).resolve().parents[1]
def load(p):return json.loads((root/p).read_bytes())
def digest(p):return hashlib.sha256((root/p).read_bytes()).hexdigest()
def check_slots():
    original=load('evidence-index.json')['files']
    assert digest('evidence-index.json')=='be89fcd4093e091f208fa57037ecdd03817fcd61ae1457a6bdb2bd2318aabb66'
    assert load('verification/handoff.json')['original_receipt_sha256']==original['verification/handoff.json']
    for p,h in original.items():
        if (root/p).is_file() and p not in ('verification/handoff.json','REPLAY.md'):
            assert digest(p)==h,p
    assert digest('protocol.json')==load('freeze.json')['protocol_sha256']==summary['protocol']
    assert digest('freeze.json')==summary['freeze']
    rows=[json.loads(r) for r in (root/'inputs/slots-5.jsonl').read_bytes().splitlines()]
    assert len(set(r['uid'] for r in rows))==len(rows)==338
    assert Counter(r['uid'][:3] for r in rows)=={'qa3':174,'qa4':164}
    lock=load('checks/selection-verify.json')
    bins=[[0,0] for _ in range(5)]
    keys=[];ds=[];dt=[]
    for r in rows:
        p,i=r['left'];u,j=r['right']
        assert p==u and 0<=i<7 and 0<=j<7 and i!=j and r['hashes'][1]!=r['hashes'][2] and r['margin']>=.3
        keys.append(f"{r['key']}/{i}/{j}\n")
        x,y=r['chars'];a,b=r['tokens']
        assert 0<x<=2100 and 0<y<=2500 and 1<=abs(x-y)<=250
        bins[(abs(x-y)-1)//50][int(x>y)]+=1
        ds.append(x-y);dt.append(a-b)
    witness=hashlib.sha256(''.join(sorted(keys)).encode()).hexdigest()
    assert witness==lock['witness']=='b4d6be7c4c9826b2216862f90809f7d1913ff852e7cbf2d1a31e4d0b6b618263'
    assert bins==[[34,34]]*4+[[33,33]]==lock['bins_short_long']
    assert sum(ds)/338==lock['mean_chars'] and sum(dt)/338==lock['mean_answer_tokens']
    assert sum(v>0 for v in dt)==169 and sum(r['champion'] for r in rows)==301
    assert digest('inputs/schedule-5.json')==lock['same_schedule_bytes_as_A2']
    for seed in ('42','43'):
        batches=load('inputs/schedule-5.json')[seed];idx=list(range(338))
        random.Random(int(seed)).shuffle(idx)
        assert [k for group in batches for mb in group for k in mb]==idx
        assert [list(map(len,g)) for g in batches]==[[2]*4]*42+[[2]]
        assert load('verification/training.json')['models']['C5s'+seed]['steps']==43
    print('338 slots, witness, 5 length bins, 2 x 43 steps verified')
def compare():
    grouped={}
    for j,sets in data['margins'].items():
        assert len(sets)==len(data['contrasts'])==6
        for (a,b),m in zip(data['contrasts'],sets):
            obs=[];x,y=models[a],models[b]
            assert len(m)==len(x['chars'])==len(y['chars'])==459
            for k,(f,r) in enumerate(m):
                diff=x['chars'][k]-y['chars'][k]
                if f is None:
                    assert r is None and diff==0
                    z=0.
                else:
                    assert abs(f)<=5 and abs(r)<=5
                    z=(f+r)/2
                raw=int(z>0)-int(z<0)
                u,v=x['legal'][k],y['legal'][k]
                assert u in (0,1) and v in (0,1)
                obs.append(dict(chars=diff,delta=z,raw=raw,cap=raw if u and v else u-v))
            label=a.split('s')[0]+'-vs-'+b.split('s')[0]
            grouped.setdefault((j,label),{})[a[-2:]]=obs
    counts={};n=0
    assert len(grouped)==6
    for (j,g),rows in grouped.items():
        if g=='C5-vs-M1':counts[j]=sum(1+z['cap'] for vals in rows.values() for z in vals)
        for key in ('42','43','mean'):
            xs=[rows['42'],rows['43']] if key=='mean' else [rows[key]]
            got=intervals.paired_stats(xs)
            target=summary['open']['judges'][j][g][key]['scores']
            assert set(target)==set(got)
            for field in got:recount.same(got[field],{k:target[field][k] for k in got[field]})
            n+=1
    assert n==18
    print('18 open contrasts, raw, cap, length residual, intercept and intervals verified')
    return counts
def ability():
    refs=load('verification/benchmark-stats.json');n=0
    lengths=np.array(data['constraint_counts']);assert len(lengths)==541 and lengths.sum()==834
    values={}
    for name,x in models.items():
        q=np.array(x['passed']);v=np.array(x['math'])
        assert len(v)==600 and set(v)<={-1,0,1} and np.all((q>=0)&(q<=lengths))
        values[name]={'IFEval':(q==lengths).astype(int),'GSM8K':(v==1).astype(int),'instruction':q}
        t=refs['per_model'][name]
        assert (q==lengths).sum()==t['IFEval']['prompts'] and q.sum()==t['IFEval']['constraints']
        assert (v==1).sum()==t['GSM8K']['correct'] and (v<0).sum()==t['GSM8K']['unknown']
    for g,info in refs['deltas'].items():
        a,b=g.split('-vs-')
        for key,ref in info.items():
            dx=np.array([values[a+'s'+s][key]-values['M1' if b=='M1' else b+'s'+s][key] for s in ('42','43')])
            den=lengths if key=='instruction' else np.ones(dx.shape[1],int)
            rng=np.random.default_rng(20261231);sim=[]
            for _ in range(50):
                sel=rng.integers(0,len(den),size=(200,len(den)))
                sim.append(dx[:,sel].sum(axis=2)/den[sel].sum(axis=1))
            matrix=np.concatenate(sim,axis=1)
            for i,seed in enumerate(('42','43','mean')):
                d,v=(dx[i],matrix[i]) if i<2 else (dx.mean(0),matrix.mean(0))
                recount.same(float(d.sum()/den.sum()),ref[seed]['point'])
                recount.same(np.quantile(v,[.025,.975]).tolist(),ref[seed]['ci95'])
                n+=1
    assert n==27
    print('27 ability contrasts and 10,000-draw clustered intervals verified')
    r=[models[k] for k in ('C5s42','C5s43')]
    return dict(ifeval=int(sum((np.array(row['passed'])==lengths).sum() for row in r)),
        exact=sum(v==1 for row in r for v in row['math']),parsed=sum(v>=0 for row in r for v in row['math']),
        over=sum(v>2500 for row in r for v in row['chars']))
summary=load('SUMMARY.json');data=load('verification/paired-numeric.json');models=data['models']
check_slots()
metrics={**compare(),**ability()}
out=gates.verdict(metrics,n_by_seed={42:[459,541,600],43:[459,541,600]},complete=True)
assert out==load('verification/integer-gates.json')['verdict'] and out['route']==summary['verdict']=='STOP_M2_CLEAN'
print(out['route'],out['gates'],metrics)
