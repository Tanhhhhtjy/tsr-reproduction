"""Convert the original public readout schema into the proposed router's development metrics."""
import json,math,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import B,F,read,read_rows,band
from validation import boot_paired
from route import concentrated,selective_qualified,public

def measure(folder):
    rows=read_rows()
    schedule=read(B/'schedule.json')['validation_direct']
    groups={k:[] for k in ['all','near','short','long']}
    mass=[];low=[];cons=[];baseline={arm:[] for arm in ('B0','B1')}
    for i in schedule:
        item=rows[i];rec=read(folder/f'{i}.json');winner=1 if item['preference_strength']<0 else 2
        assert rec['winner']==winner and rec['row']==i and len(rec['orders'])==2
        original=read(F/'public'/'B0'/f'{i}.json')
        assert all(o['prefix_sha256']==old['prefix_sha256'] and o['flip']==bool(j) for j,(o,old) in enumerate(zip(rec['orders'],original['orders'])))
        d0,d1=[o['a']-o['b'] for o in rec['orders']];m=(d0-d1)/2;p=(d0+d1)/2
        pred=1 if m>0 else 2 if m<0 else 0;ok=int(pred==winner);agree=abs(m)>abs(p)
        assert (m,pred,int(agree))==(rec['margin'],rec['prediction'],rec['agreement'])
        short=len(item[f'response_{winner}'])<len(item[f'response_{3-winner}'])
        entry=(ok,agree,abs(m)<math.log(3),short)
        groups['all'].append(entry);groups['short' if short else 'long'].append(entry)
        if band(item)=='near':groups['near'].append(entry)
        for arm in baseline:
            ref=read(F/'public'/arm/f'{i}.json');baseline[arm].append(int(ref['prediction']==winner))
        values=[o['z_ab'] for o in rec['orders']];assert all(math.isfinite(z) and 0<=z<=1.00001 for z in values)
        mass.extend(values)
    assert [len(groups[k]) for k in ('all','short','long','near')]==[290,118,172,74]
    decisions=[x[0] for x in groups['all']]
    gains={arm:boot_paired(v,decisions) for arm,v in baseline.items()}
    below=[r for r in groups['all'] if r[2]];above=[r for r in groups['all'] if not r[2]]
    d=dict(ok=sum(decisions),agree=sum(r[1] for r in groups['all']),gain_lo=gains['B0']['lo'],min_z=min(mass),mean_z=statistics.mean(mass),low_n=len(below),low_errors=sum(not r[0] for r in below),low_flips=sum(not r[1] for r in below))
    for name in ('near','short','long'):d[name+'_ok']=sum(r[0] for r in groups[name])
    q=dict(kept=len(above),kept_ok=sum(r[0] for r in above),kept_short=sum(r[3] for r in above),kept_long=sum(not r[3] for r in above),kept_short_ok=sum(r[3] and r[0] for r in above))
    return dict(dev=d,paired_gains=gains,public_qualified=public(d),selective_trigger=concentrated(d),selective=q,selective_qualified=selective_qualified(q),coverage=q['kept']/290,conditional_accuracy=q['kept_ok']/q['kept'] if q['kept'] else None,unconditional_kept_correct=q['kept_ok']/290)
if __name__=='__main__':print(json.dumps(measure(Path(sys.argv[1])),indent=2,allow_nan=False))
