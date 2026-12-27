from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import *
from drive import idle
import ast
assert not os.environ.get('CUDA_VISIBLE_DEVICES') and not list((R/'raw').iterdir())
j=local('inputs/jobs.json');k=local('inputs/ids.json');pin=local('checks/binding.json')
assert len(j)==len(k)==len({n['id'] for n in j})==850 and pin['n_overlap']==0
assert all(n['n']==len(k[n['id']]) and n['bind']==sha(canon(k[n['id']])) and (n['part']=='control')==(i<32) for i,n in enumerate(j))
assert all(set(n)=={'id','bind','n','part'} for n in j) and set(k)=={n['id'] for n in j}
assert all(all(isinstance(v,int) and v in range(128256) for v in s) for s in k.values())
assert all(hfile(R/p)==v for p,v in pin['digests'].items())
assert local('checks/assets.json')['passed'] and local('checks/assets.json')['binding']==hfile(R/'checks/binding.json')
assert max(map(len,k.values()))<local('checks/assets.json')['window']
assert pin['checks']['truncations']==0 and pin['checks']['safe_old'] and pin['checks']['safe_fresh']
assert all(hfile(P/f)==v for f,v in pin['input_sources'].items())
ck=archive(C,'private/control-key.json');ctrl=local('private/controls.json')
labels=[]
for t in ctrl:
 v=ck[t['key']]
 labels.append(dict(id=t['id'],case=v['group']+'/'+str(v['k']),side='ok' if v['expected']=='N' else 'bad'))
write('inputs/control-criterion.json',labels)
# Tests use non-model constants.
test=[dict(id=r['id'],Z=1.,expected=4. if r['side']=='ok' else 1.) for r in labels]
assert witness(test,labels)['success']
assert not witness([{**x,'expected':5.} for x in test],labels)['success']
assert not witness([{**x,'Z':.49} for x in test],labels)['success']
assert not witness([{**x,'expected':2.} if r['case'].startswith('fact/') else x for r,x in zip(labels,test)],labels)['success']
assert health([dict(Z=1)]*19+[dict(Z=.1)])['passed'] and not health([dict(Z=1)]*18+[dict(Z=.1)])['passed']
ok=['0','GPU-abc','NVIDIA A800','0','0']
assert idle((ok,set())) and not idle((ok,{34})) and not idle((ok[:3]+['21','0'],set())) and not idle((ok[:-1]+['6'],set()))
src=['orig','policy','bind','checkpoint','worker','drive','freeze']
for name in src:ast.parse((R/'src'/(name+'.py')).read_text())
assert not any(t for t in ast.walk(ast.parse((R/'src/worker.py').read_text())) if isinstance(t,ast.Attribute) and t.attr in ['generate','train','backward','step'])
write('checks/preflight.json',dict(passed=True,distinct=len(j),historical_duplicates=0,per_input_bind=True,control_keys=len(labels),control_inverted_from_challenge_yes=True,control_scenarios=4,validation_boundary=True,source_manifest_count=len(pin['input_sources']),full_ids=True,full_uuid_required=True,idle_cpu_cases=4,training=0,api=0,tokens_over_2048=6,no_cut=True))
files=[R/'src'/(name+'.py') for name in src]+[R/'inputs/control-criterion.json',R/'checks/binding.json',R/'checks/assets.json',R/'checks/preflight.json',A/'DECISION.md']+[R/p for p in pin['digests']]+[P/p for p in pin['renderer']]
doc=dict(state='FROZEN',mode='prior_development_only',pins={rel(z):hfile(z) for z in files},digits=[16,17,18,19,20],precision='BF16 eager batch one exact fp32 widening of last row, readout float64 T1',max_different_prompts=850,first_control_repeat=1,control=dict(min_z=.5,mean_z=.90,min_fact_right=1,min_other_right=1),main=dict(m1_only=True,minimum_discrete=5,old=138,changed_possible=71,other=115,fresh_contrast_only=True,old_two_prior_overlap_excluded=2,other_readout_no_maximum_effect=True,labels='YY pass, NN fail, unresolved separate',keep_if_same_grade=True,comparators=['first','shortest'],report=['longest','uniform','Y+fixed_R_N','highY+lowN','highN+lowY','matched_gap_le100'],both_p_le=.05,pmethod='exact one-sided discordant McNemar',bootstrap=100000,seed=20261221,secondary='all grade-5 topics delta vs first positive and fresh near AUC > 0.5 with more above than below',decision='development review only'),allow_training=False,allow_api=False,allow_generated_text=False)
write('protocol.json',doc)
write('freeze.json',dict(sha256=hfile(R/'protocol.json'),utc=utc(),before_logits=True))
assert protocol()==doc
print('FROZEN',canon(local('freeze.json')))

