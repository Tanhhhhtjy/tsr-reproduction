from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fixtures import test
import ast
assert not list((R/'raw').iterdir()) and not (R/'freeze.json').exists()
ast.parse((R/'src/worker.py').read_text())
decision()
assert inventory()==read('checks/assets.json')['data']
assert read('checks/verified-layouts.json')['edges']==6518
assert sha(R/'src/audit.py')==read('checks/verified-layouts.json')['code']
f=test()
files=['src/'+name+'.py' for name in ['base','bind_assets','organize','audit','trie','law','fixtures','worker','freeze']]
files+=['inputs/jobs.json','inputs/batches.json','inputs/terms.json','private/links.json','checks/assets.json','checks/prepared.json','checks/verified-layouts.json']
binding={k:sha(R/k) for k in files}
out=dict(decision=sha(decision()),binding=binding,tests=f,state='FROZEN_STANDALONE_DEVELOPMENT_ONLY',names=models,cores=8,priority=19,
   goal='unchanged prompts from split, each value at a single native token conditioned on exact field markers, no EOS event',
   specification='B=current M1, T=temporary Mf1, O=past M0. Paths BB, BT, TB, TT. O only for the rejected pool.',
   raw='P(true first)*P(true second|right first), T=1 full vocab; p(any of seven) for scale only',
   mirror='conditionally mask to 2 choices per position, M1 ranks by unmasked log-joint, 7 independent samples per side, ties smaller token pair, strict separation to pair',
   cases=128,sources=32,arrays_per_model=384,gpu=0,fit=0,sample=0,new_votes=0,external=0,dtype='torch.float32',
   bootstrap=dict(arms=['TT-BB','BT-BB','BT-TT','TB-BB','TB-TT'],level=.99,unit='source',groups='operation x rule',B=100000,seed=20261227,type='percentile/linear',zero_gain='fail',positive='both simultaneous lower endpoints above 0 for one switch, development follow-up only'),
   implementation='prefix-tree causal FP32 CPU attention with direct-path checks (two positions per model from audit.py); no gradient; sealed jointly before linkage',
   tol=.005,top1='same for both',order=list(models),split_unchanged='STOP_INSTRUMENT',tokens=3*6518+580)
h=save('protocol.json',out)
print(save('freeze.json',dict(sha256=h,no_outputs=True,utc=now(),files=len(binding))))
print(h,flush=True)
