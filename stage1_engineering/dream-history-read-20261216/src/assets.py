import sys,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
pins={};r={};hist={}
for k,step in zip(A,[180,144,123]):
 m=models[k]
 z=read(m/'.done.json')
 assert z['global_step']==step and z['run_id']=='tsr-stage1-a800-rebuild-20261119T095410Z'
 cfg=read(m/'config.json');assert cfg['torch_dtype']=='bfloat16' and cfg['num_hidden_layers']==32 and cfg['model_type']=='llama'
 if k!='M0':
  parent='M0' if k=='M1' else 'M1';assert cfg['_name_or_path']==str(M/parent)
  y=(B/'run/configs'/(k+'.yaml')).read_text()
  assert all(l+'\n' in y for l in ['model_name_or_path: '+str(M/parent),'max_length: 2048','max_prompt_length: 512','beta: 0.1'])
 hist[k]=dict(step=step,run=z['run_id'],yaml=hfile(B/'run/configs'/(k+'.yaml')),done=hfile(m/'.done.json'))
 for key in ['config.json','generation_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','model.safetensors.index.json']+[p.name for p in sorted(m.glob('*.safetensors'))]:
  paths=m/key;pins[paths]=z['files'][key]
 assert len({v for v in read(m/'model.safetensors.index.json')['weight_map'].values()})==4
for k in ['tokenizer.json','tokenizer_config.json']:
 assert len({v for p,v in pins.items() if p.name==k})==1
assert len(pins)==30 and len({read(m/'tokenizer_config.json')['chat_template'] for m in models.values()})==1
maps=[read(m/'special_tokens_map.json') for m in models.values()]
assert maps[1]==maps[2] and maps[0]['pad_token']==maps[1]['pad_token']['content']=='<|end_of_text|>'
assert {k:v for k,v in maps[0].items() if k!='pad_token'}=={k:v for k,v in maps[1].items() if k!='pad_token'}
assert not any(v for k,v in maps[1]['pad_token'].items() if k!='content')
def validate(p):
 h=hfile(p)
 assert h==pins[p],p
 st=p.stat()
 return str(p.relative_to(P)),[h,st.st_size,st.st_mtime_ns]
with concurrent.futures.ThreadPoolExecutor(max_workers=3)as executor:files=dict(executor.map(validate,pins))
assert all(files[k]==v for k,v in read(J/'checks/assets.json')['files'].items() if k in files)
write(R/'checks/assets.json',dict(verified=True,files=files,steps=hist,script=hfile(__file__)))
print('30 files content matched',sum(z[1] for z in files.values()))
