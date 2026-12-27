"""CPU perturbation tests. No model loading or optimization."""
import json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
from fractions import Fraction
def main():
    pin=binding();schedule=load(OUT/'audit/masked-schedule.json');a=load(OUT/'audit/verification.json')
    rows=load(PARENT/'locks/candidates.json')[:5108]
    checks=[]
    for b in schedule:
        term=[]
        for e in b['pairs']:
            w=float(Fraction(*e['weight']))
            # Deliberately assign distinct arbitrary losses to every position.
            l=math.log1p(math.exp((e['position']%17-8)/10))
            term.append(l*w)
        def block(terms):return .8*sum(t*e['mask'] for e,t in zip(b['pairs'],terms))/4+.2*.03125
        ref=.8*sum(t for t,e in zip(term,b['pairs']) if e['mask'])/4+.2*.03125
        assert ref==block(term)
        for j,e in enumerate(b['pairs']):
            assert e['row']==rows[e['position']]['row'] and e['weight']==rows[e['position']]['weight']
            if e['mask']:continue
            tx=list(term);tx[j]+=1e9;assert block(tx)==ref
            checks.append({'block':b['step'],'slot_zero_based':j,'row':e['row'],'masked_perturbation_delta':0})
    assert sorted(x['block'] for x in checks)==a['affected_blocks']
    put('preflight/cpu-mask.json',dict(verified=True,binding=pin,tested_blocks=len(schedule),affected=checks,fixed_denominator=4,replay_coefficient=.2,
           note='Synthetic loss and perturbation witness. Real GPU masked smoke is separately gated.'))
if __name__=='__main__':main()

