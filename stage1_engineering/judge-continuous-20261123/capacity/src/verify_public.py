import math,random,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from route import public,concentrated,selective_qualified
from common import read_rows
def check():
    isolate('public-verify')
    d=arm_dir(ARM);dev=load(d/'development.json');schedule=load(B/'schedule.json')['validation_direct'];rows=read_rows()
    assert len(schedule)==len(set(schedule))==290 and len(list((d/'public').glob('*.json')))==290
    assert dev['verified'] and dev['adapter']==sha(soup_path()/'adapter_model.safetensors')
    grades=[];zs=[];bad=[];bins={'short':[],'near':[],'long':[]};others={n:[] for n in ('B0','B1','P','L')};tracked={}
    for i in schedule:
        p=d/'public'/f'{i}.json';pin(p,dev['readout_hashes'][str(i)]);r=load(p);item=rows[i]
        winner=1 if item['preference_strength']<0 else 2
        assert r['row']==i and r['winner']==winner
        assert r['prompt_sha256']==hashlib.sha256(item['prompt'].encode()).hexdigest()
        ab,ba=r['orders'];assert ab['flip']==False and ba['flip']==True
        x,y=(o['a']-o['b'] for o in (ab,ba));margin=(x-y)/2
        pred=1 if x>y else 2 if x<y else 0;ok=int(pred==winner);agree=int(x*y<0)
        assert (pred,agree,margin)==(r['prediction'],r['agreement'],r['margin'])
        local=[]
        for v in (ab,ba):
            z=sum(math.exp(v[key]-v['log_normalizer']) for key in ['a','b'])
            assert abs(z-v['z_ab'])<1e-12 and 0<=z<=1.00001
            zs.append(z);local.append(z)
            if z<.5:bad.append(dict(row=i,flip=v['flip'],z=z))
        if i in [8732,9040]:tracked[str(i)]=local
        a,b=[len(item['response_'+str(j)]) for j in (winner,3-winner)]
        e=(ok,agree,abs(margin)<math.log(3));grades.append(e);bins['short' if a<b else 'long'].append(e)
        if 5*abs(a-b)<=max(a,b):bins['near'].append(e)
        for k in others:
            folder=OLD/'public'/k if k in ('B0','B1') else PARENTS[k]/'public'
            ref=load(folder/f'{i}.json')
            assert [v['prefix_sha256'] for v in ref['orders']]==[v['prefix_sha256'] for v in r['orders']]
            aa,bb,cc,dd=ref['logits'];refpred=1 if aa-bb>cc-dd else 2 if aa-bb<cc-dd else 0
            others[k].append((int(refpred==winner),int((aa-bb)*(cc-dd)<0)))
    assert len(zs)==580 and [len(bins[k]) for k in ('short','near','long')]==[118,74,172]
    def boot(values):
        rng=random.Random(20261123);n=len(values)
        draws=sorted(sum(values[j] for j in rng.choices(range(n),k=n))/n for _ in range(1000))
        return dict(point=sum(values)/n,lo=draws[24],hi=draws[974])
    paired={k:{label:boot([a[j]-b[j] for a,b in zip(grades,base)]) for j,label in enumerate(('accuracy','agreement'))} for k,base in others.items()}
    assert all(paired[k]==dev['paired'][k] for k in ('B0','B1'))
    z=dict(ok=sum(a for a,b,c in grades),agree=sum(b for a,b,c in grades),gain_lo=paired['B0']['accuracy']['lo'],min_z=min(zs),mean_z=statistics.mean(zs),low_n=sum(c for a,b,c in grades),low_errors=sum(not a for a,b,c in grades if c),low_flips=sum(not b for a,b,c in grades if c))
    for k in bins:z[k+'_ok']=sum(a for a,b,c in bins[k])
    assert z==dev['dev']
    gates=dict(mass_min=z['min_z']>=.5,mass_mean=z['mean_z']>=.9,gain=z['gain_lo']>0,consistency=z['agree']>=232,short=z['short_ok']>=65,near=z['near_ok']>=49,long=z['long_ok']>=146)
    assert all(gates.values())==dev['public_qualified']==public(z)
    diagnostic=dict(trigger=concentrated(z),counts=dev['selective'],qualifies=selective_qualified(dev['selective']))
    put(d/'public-verification.json',dict(verified=True,passed=all(gates.values()),gates=gates,dev=z,paired=paired,Q=diagnostic,bad_z_directions=bad,prior_P_anomaly_rows=tracked,raw_directions=len(zs),public_receipt=sha(d/'development.json'),code=sha(Path(__file__))))
if __name__=='__main__':check()

