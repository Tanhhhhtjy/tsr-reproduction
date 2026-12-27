"""Check the accounting boundary against old source paths, configs and preserved endpoint labels."""
import sys,pathlib,ast,statistics
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
root=prior(D,'checks/token-layout.json')
for p,h in root['sources'].items():bound(P/p,h)
def source(name):
 path,=[k for k in root['sources']if k.endswith(name)]
 return (P/path).read_text()
def line(code,q):
 return [i for i,l in enumerate(code.splitlines(),1)if q in l]
trainer=source('/dpo_trainer.py')
config=source('/self_generate_vllm_all_generate.py')
stop=source('/stop_checker.py')
loc={'chosen_eos':line(trainer,'chosen_input_ids = chosen_input_ids + [tokenizer.eos_token_id]'),
    'rejected_eos':line(trainer,'rejected_input_ids = rejected_input_ids + [tokenizer.eos_token_id]'),
    'sigmoid':line(trainer,'self.loss_type == "sigmoid"'),'label':line(trainer,'torch.zeros_like(prompt_attention_mask), completion_attention_mask'),
    'sum':line(trainer,'all_logps = per_token_logps.sum(-1)'),
    'stop':line(stop,'seq.get_last_token_id() == seq.eos_token_id'),'token':line(config,'stop = self.tokenizer.eos_token')}
assert all(loc.values())
c,=[z for z in ast.walk(ast.parse(config))if isinstance(z,ast.Call) and ast.unparse(z.func)=='SamplingParams']
assert root['parameters']=={k.arg:ast.unparse(k.value)for k in c.keywords}
assert root['parameters']['stop']=='self.tokenizer.eos_token' and 'ignore_eos'not in root['parameters']
assert 'ignore_eos: bool = False'in source('/sampling_params.py')
for model in ['M1','Mf1']:
 cfg=json.loads(source(model+'/tokenizer_config.json'))
 assert cfg['eos_token']=='<|end_of_text|>'and '+ eos_token' in cfg['chat_template']
 assert all(json.loads(source(model+'/'+c+'.json'))['eos_token_id']==128001 for c in ['config','generation_config'])
layout=prior(D,'inputs/layouts.json')
tails=prior(D,'checks/token-bounds.json')
assert len(tails)==len(layout)==139
assert all([j for j,c in enumerate(t['suffix'])if c==128001]==[len(t['suffix'])-3,len(t['suffix'])-1] and t['suffix'][-2]==198 for k in layout.values()for t in k['candidates'])
rows=read('checks/rows.json')
assert rows.keys()==tails.keys()
loss=lambda x:math.log1p(math.exp(-.1*x))
stats={}
for group,flag in [('all',None),('against',-1),('aligned',1),('unknown',0)]:
 ids=[k for k,r in rows.items()if flag is None or r['v']['sign']==flag]
 def by(bound):
  f=lambda k:loss(tails[k][bound]) if flag in [None,1] else loss(-tails[k][bound]) if flag==-1 else None
  return None if flag==0 else statistics.mean(f(k)for k in ids)
 summary={k:by(k) for k in ('total','no_append','live','body')}
 if flag!=0:
  summary['adding_last']=summary['no_append']-summary['total']
  summary['adding_newline']=summary['live']-summary['no_append']
  close(summary['adding_newline']+summary['adding_last'],summary['live']-summary['total'])
 summary['n']=len(ids)
 summary['max_absolute_newline_contribution']=max(abs(tails[k]['line']*.1)for k in ids)
 stats[group]=summary
b=read('checks/paired-boundaries.json')['results']['all']['full_minus_live']
for group,t in [('all','old_label'),('against','R'),('aligned','H')]:
 rec=stats[group];close((rec['live']-rec['total'])*rec['n']/139,b[t])
save('checks/source-locations.json',dict(previous=root['sources'],sources=pins,locations=loc,candidates=278,parts=stats))
print(loc)
for key,v in stats.items():print(key,v)
