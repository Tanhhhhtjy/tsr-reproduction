from pathlib import Path
import json,sys
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).parent))
from route import guarded_action,action,selective_qualified,concentrated,public,retention
from layout import save
def dev(agree=232,short=65,long=150,near=49,gain=.01,**other):
    return dict(agree=agree,short_ok=short,long_ok=long,ok=short+long,near_ok=near,gain_lo=gain,min_z=.95,mean_z=.999,low_n=0,low_errors=0,low_flips=0)|other
def gen(lo=-.03,point=0.,hi=.03,empty=0):
    x=dict(lo=lo,point=point,hi=hi,empty_gain_lo=empty,refusal_gain_lo=0)
    return {key:x.copy() for key in ['IFEval','GSM8K']}
checks=[]
def test(name,state,wanted):
    got=action(state);assert got==wanted,(name,got,wanted)
    checks.append(dict(name=name,action=got))
test('start',{},['FIT_PUBLIC','O'])
test('global pin problem',{'shared_blocker':'bad_hash'},['BLOCK_SHARED','bad_hash'])
A={'dev':dev(short=58)};B={'dev':dev(agree=228)}
test('O isolated failure',{'arms':{'O':A}},['FIT_PUBLIC','L'])
test('invalid O independent L',{'arms':{'O':{'invalid':'nonfinite'}}},['FIT_PUBLIC','L'])
test('complement',{'arms':{'O':A,'L':B}},['FIT_PUBLIC','OL'])
test('no complement',{'arms':{'O':A,'L':A}},['GROUP_FRONTIER_REVIEW','all eligible mechanisms exhausted'])
test('label instrument failed',{'arms':{'O':{'dev':dev(min_z=.1)}}},['FIT_PUBLIC','L'])
q=dev(short=58,low_n=82,low_errors=45,low_flips=40)
test('selective diagnostic',{'arms':{'O':{'dev':q}}},['MEASURE_SELECTIVE','O'])
test('no selective promotion',{'arms':{'O':{'dev':q,'selective':{'qualified':True}}}},['FIT_PUBLIC','L'])
test('primary gate',{'arms':{'O':{'dev':dev()}}},['GEN_GUARD','O'])
r={'dev':dev(),'retention':gen(-.12,-.10,-.07)}
test('clear loss',{'arms':{'O':r}},['REGISTER_REPAIR','O'])
test('one repair',{'arms':{'O':r},'repair_parent':'O'},['FIT_PUBLIC','R'])
test('repair fails public',{'arms':{'O':r,'R':A},'repair_parent':'O'},['FIT_PUBLIC','L'])
test('repair fails retention',{'arms':{'O':r,'R':r},'repair_parent':'O'},['FIT_PUBLIC','L'])
test('wide retention',{'arms':{'O':{'dev':dev(),'retention':gen(-.07,0,.07)}}},['FIT_PUBLIC','L'])
base={'arms':{'O':{'dev':dev(),'retention':gen()}}}
test('seal',base,['SEAL','O'])
base['sealed']='O'
test('once',base,['TSR_ONCE','O'])
for good in [True,False]:
    s=deepcopy(base);s['arms']['O']['tsr']={'equal_ba':.70,'equal_lo':.51 if good else .50,'short_ok':4}
    test('audit even if TSR '+str(good),s,['TRANSFER_AUDIT','O'])
    s['arms']['O']['xfer']={'verified':True}
    test('final '+str(good),s,['GROUP_PASS_REVIEW' if good else 'GROUP_TRANSFER_LIMIT','O'])
assert not public(dev(gain=0)) and public(dev(gain=1e-5)) and not public(dev(agree=231))
assert retention(gen(-.05,0,.05))=='pass' and retention(gen(empty=.06))=='loss'
assert not selective_qualified(dict(kept=208,kept_short=95,kept_long=113,kept_ok=172,kept_short_ok=60))
test('isolated mechanisms unavailable',{'arms':{'O':{'invalid':'OOM'},'L':{'invalid':'nonfinite'}}},['GROUP_TECHNICAL_INCOMPLETE','independent eligible arms exhausted; isolate unmeasured mechanisms'])
budget=dict(gpu_cards=1,api_calls=0,fits_started=0,tsr_openings=0,gpu_hours_used=38.5,next_gpu_hours=1.5)
assert guarded_action({'budget':budget})==['FIT_PUBLIC','O']
assert guarded_action({'live':True})[0]=='BLOCK_SHARED'
assert guarded_action({'budget':budget|{'next_gpu_hours':1.51}})[0]=='BLOCK_SHARED'
assert guarded_action({'budget':budget|{'fits_started':4}})[0]=='BLOCK_SHARED'
assert guarded_action(base|{'budget':budget|{'tsr_openings':1}})[0]=='BLOCK_SHARED'
from transfer_profile import classify
source=dict(agreement=.8,low_fraction=.2)
target=dict(min_z=.6,mean_z=.99,low_fraction=.2,agreement=.8)
assert classify(target|{'min_z':.49},source)=='check_native_label_readout'
assert classify(target|{'agreement':.65},source)=='inspect_order_effect_by_length_and_turn'
assert classify(target|{'low_fraction':.35},source)=='inspect_margin_support_by_length_and_turn'
assert classify(target,source)=='inspect_stable_decisions_and_public_human_vote_disagreement'
save('routes-final.json',dict(passed=True,synthetic_states=len(checks),checks=checks,boundary_checks=True,budget_checks=5,transfer_profiles=4,external_calls=0,training_runs=0))
print('PASS',len(checks),'transition witnesses and numeric boundary checks')
