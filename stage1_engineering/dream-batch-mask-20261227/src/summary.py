import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
import example
proof=read('checks/independent.json')
assert proof['verified']and all(h(k)==v for k,v in proof['pins'].items())
obs=read('checks/actual.json')
g=read('checks/lengths.json')
fixture=obs['fixtures']
for k,v in [('alone',[[5,11,10]]),('with_shorter',[[5,11,10]]+[[3,9,8]]*3),
 ('with_longer_prompt',[[5,11,10],[6,9,8]]+[[3,9,8]]*2),('tied',[[5,11,11],[6,9,8]]+[[3,9,8]]*2),
 ('reverse_order',[[5,10,11],[6,9,8]]+[[3,9,8]]*2)]:
 assert list(map(list,example.counted(v)))==fixture[k]['scored']
cases=0
for d in g.values():
 for j in range(0,len(d),32):
  step=d[j:j+32]
  for i in range(8):
   for group0 in [step[4*i:4*i+4],step[i::8]]:
    assert example.counted(group0,fixed=True)==[(h0,r)for p,h0,r in group0]
    assert example.counted(group0,stop=True)==[(h0-2,r-2)for p,h0,r in group0]
    cases+=len(group0)
assert cases==25472
meta=read('checks/inputs.json')
s=read('checks/masks.json')
v=read('checks/effect.json')
w=read('checks/joint.json')
summary=dict(replay='REBUILT_DATA_SAME_GROUP_OF_32_COUNTERFACTUAL_PARTITION',settings=meta['configs'],versions=meta['versions'],a800_verified=s['tables']['total']['single'],counterfactual=s['tables'],
 tested_sides=obs['counts'],numeric_effect=v['results']['all'],joint=w,pair_check_both_fixes=cases,
 flags={'no_H200_rows':True,'no_direct_attribution_to_quality':True,'not_parameter_updates':True,'no_change_to_historical_baselines':True},
 origin={k:h('checks/'+k+'.json')for k in ('masks','effect','joint','actual','independent','inputs')},
 no_training=True,device='cpu',weights=False,gpu_hours=0,external=0,model_examples=0,decision=dec,src=h(Path(__file__)),demo=h(R/'src/example.py'))
print(out('summary.json',summary))
