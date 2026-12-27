import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from route import public,retention
def check():
    exact=load(PH3/'runs/PL/retention.json')
    original=load(PH3/'runs/PL/public-verification.json')['dev']
    assert public(original) and retention(exact['records'])=='inconclusive'
    checks={}
    for k,v in dict(gain_lo=0,agree=231,short_ok=64,near_ok=48,long_ok=145,min_z=.499,mean_z=.899).items():
        trial=dict(original,**{k:v})
        trial['ok']=trial['short_ok']+trial['long_ok']
        assert not public(trial);checks[k]=True
    assert all(len(exact['raw'][t]['grades']['B0'])==200 for t in ['GSM8K','IFEval'])
    assert load(OUT/'checks/layout.json')['passed']
    put(OUT/'checks/route-preflight.json',dict(passed=True,historical_PL_public_pass=True,historical_PL_retention='inconclusive',
        single_gate_fail_witnesses=checks,base_scores_per_task=200,layout_sha=sha(OUT/'checks/layout.json'),script=sha(Path(__file__))))
if __name__=='__main__':check()
