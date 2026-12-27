"""Synthetic study power only. Reads the frozen strata, never model predictions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study import *
from gates import CLOSED_MINIMUM, CLOSED_NET_MINIMUM, power
import numpy as np
from scipy.stats import binom
def run():
    held=read(HOME/'private/held-pairs.json');rows=sorted({r['source']:(r['style'],r['label_type']) for r in held}.items())
    filters=[np.array([fn(*v) for k,v in rows]) for fn in (lambda s,t:s.startswith('dual'),lambda s,t:t=='discrete',lambda s,t:s=='natural_cot')]
    assert len(rows)==192 and [int(f.sum()) for f in filters]==[96,96,48]
    g,l=np.indices((193,193));P=binom.sf(g-1,g+l,.5)
    output={}
    for name,r,up,down in [('design',.90,.25,.07),('smaller_gain',.85,.20,.10),('thin_gain',.85,.13,.08)]:
        rng=np.random.default_rng(20261205);n=20000;hits=0
        for _ in range(n//200):
            good=rng.random((200,192))<r;rel=[];nets=[]
            for base in range(2):
                flip=rng.random((200,192));gained=(good&(flip<up/r)).sum(1);lost=((~good)&(flip<down/(1-r))).sum(1)
                nets.append(gained-lost);rel.append(P[gained,lost])
            ok=(good.sum(1)>=CLOSED_MINIMUM['all'])&(np.minimum(*rel)<=.025)&(np.maximum(*rel)<=.05)&(np.minimum(*nets)>=CLOSED_NET_MINIMUM)
            for mask,key in zip(filters,('dual','discrete','natural_cot')):
                ok &= good[:,mask].sum(1)>=CLOSED_MINIMUM[key]
            hits+=int(ok.sum())
        y=hits/n
        output[name]=dict(assumed_terminal_source_accuracy=r,MC_conjunction=y,MC_standard_error=(y*(1-y)/n)**.5,
                          marginal_exact=power(192,up,down),MC_hits=hits,n_trials=n,seed=20261205)
    # Keep the previous design benchmark visible. The owner fixed the gates and
    # sample size and requested reporting power even when the benchmark is missed.
    design=output['design']
    design['lower_MC_bound']=design['MC_conjunction']-1.96*design['MC_standard_error']
    design['power_reference']=.80
    design['power_reference_met']=design['lower_MC_bound']>=design['power_reference']
    save(HOME/'checks/power.json',output)
    print({k:round(v['MC_conjunction'],4) for k,v in output.items()})
if __name__=='__main__':run()
