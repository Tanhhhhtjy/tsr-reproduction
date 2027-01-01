from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
cpu();guard()
stamp=read(pin(LM/'.done.json'))
models={}
for name,base,manifest in [('M1',LM,{k:v for k,v in stamp['files'].items() if '/'not in k and k.endswith(('.json','.safetensors'))}),('judge',QW,{k:v[0]for k,v in read(pin(Q_PIN))['files'].items()})]:
 actual={}
 for k,want in sorted(manifest.items()):
  p=base/k
  assert file(p)==want,k
  actual[k]=[want,p.stat().st_size,p.stat().st_mtime_ns]
 n=sum(k.endswith('.safetensors') for k in actual)
 assert n==(4 if name=='M1' else 8)
 models[name]=actual
 print(name,'pinned shards',n)
pin(PC)
x=read(pin(B1/'validator-lock.json'))
for p,v in x['software_hashes'].items():assert file(p)==v
dump(K/'assets.json',dict(sources=models,adapter=file(PC),step=stamp['global_step'],run=stamp['run_id'],validator=file(B1/'validator-lock.json'),validator_files=len(x['software_hashes'])))
print('assets verified',file(K/'assets.json'))
