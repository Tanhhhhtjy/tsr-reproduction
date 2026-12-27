from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
assert not os.environ.get("CUDA_VISIBLE_DEVICES")
sys.path.insert(0,str(S))
import j1,transformers,torch
p=read(S/'formal/j1/provenance.json')
assert p['j1_source']==hfile(S/'j1.py') and p['prompt_source']==hfile(j1.UP)
assert p['transformers']==transformers.__version__ and p['torch']==torch.__version__
cfg=read(M/'config.json')
manifest=read(M/'.done.json')
pin=j1.checkpoint(M)
assert p['weights']==pin and all(manifest['files'][k]==v for k,v in pin.items())
assert manifest['run_id']==local('checks/binding.json')['run']
jobs=local('inputs/jobs.json')
maximum=max(j['n'] for j in jobs)
assert maximum<cfg['rope_scaling']['original_max_position_embeddings']<cfg['max_position_embeddings']
print('verified',len(pin),'files',manifest['run_id'],maximum,'tokens',sum(t['n']>2048 for t in jobs),'over tokenizer default',flush=True)
write('checks/assets.json',dict(sha=pin,files={f:[(M/f).stat().st_size,(M/f).stat().st_mtime_ns] for f in pin},model=rel(M),code=hfile(S/'j1.py'),cfg_source=hfile(S/'formal/j1/provenance.json'),render=hfile(j1.UP),run=manifest['run_id'],max=maximum,over_2048=sum(t['n']>2048 for t in jobs),context=cfg['max_position_embeddings'],window=cfg['rope_scaling']['original_max_position_embeddings'],torch=str(torch.__version__),transformers=transformers.__version__,binding=hfile(R/'checks/binding.json'),truncated=0,passed=True))

