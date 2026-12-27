"""Read-only cross-check with original preference data preprocessing and physical tokens."""
from pathlib import Path
from typing import Literal,Any
import sys,ast,collections,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
def fn(path,name,ex):
 # Extract only trusted project trainer utilities. Model and candidate sources are data only.
 ns=dict(Literal=Literal,Any=Any,**ex)
 t=ast.parse(path.read_text());sel=[z for z in ast.walk(t) if isinstance(z,ast.FunctionDef) and z.name==name];assert len(sel)==1
 z=sel[0];z.decorator_list=[]
 exec(compile(ast.Module(body=[z],type_ignores=[]),str(path),'exec'),ns,ns)
 return ns[name]
def main():
 d=read(R/'inputs/layouts.json');m=read(R/'inputs/mapping.json')
 trainer=C/'scripts/run_dpo.py';original=C/'src/alignment/data.py';trl=B/'env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
 chat=fn(original,'apply_chat_template',dict(is_openai_format=fn(original,'is_openai_format',{}),maybe_insert_system_message=fn(original,'maybe_insert_system_message',{})))
 tokenize=fn(trainer,'_tokenize_row_with_bos',dict(_orig_tokenize_row=fn(trl,'tokenize_row',{})))
 t=AutoTokenizer.from_pretrained(M/'M1',local_files_only=True,trust_remote_code=False)
 for role in A:
  assert read(M/role/'tokenizer_config.json')['chat_template']==t.chat_template
 assert 'ref_model = model' in trainer.read_text()
 test=trl.read_text()
 for q in ['input_ids = input_ids[:, : self.args.max_length]','all_logps = per_token_logps.sum(-1)','if self.loss_type == "sigmoid"','logits = logratios - ref_logratios','-F.logsigmoid(self.beta * logits)']:
  assert q in test
 assert set(m)==set(d)==set(read(L/'inputs/mapping.json'))-set(read(R/'checks/withdrawn.json'))
 data=[json.loads(x) for x in open(B/'run/data/iter1/D1/train.json')]
 tokens=0;cut=[]
 for i,z in m.items():
  row=data[z['raw_index_zero_based']]
  assert digest(row['prompt'])==z['q'] and digest(row['chosen'][-1]['content'])==z['H'] and digest(row['rejected'][-1]['content'])==z['R']
  j=chat(row,t,'dpo',True);v=tokenize({k:j['text_'+k]for k in ('prompt','chosen','rejected')},t,512,None,False)
  pre=v['prompt_input_ids'];assert pre==d[i]['prefix']
  ys=[v[k+'_input_ids']for k in ['chosen','rejected']]
  # For a single pair with equal prompt lengths, left flush shifts nothing. At least
  # one row is unpadded at the last column. Actual training truncates on the right.
  w=min(2048,len(pre)+max(map(len,ys)))
  assert w==d[i]['cap']
  for f,x in zip(ys,d[i]['candidates'],strict=True):
   assert f[:w-len(pre)]==x['suffix'] and x['length']==len(f)
   tokens+=len(x['suffix'])
   if len(f)>w-len(pre):cut.append(i)
 assert tokens==read(R/'checks/stats.json')['counts']['inferred']
 z=dict(passed=True,topic=len(m),tokens=tokens,answer_truncated=len(cut),hashes={str(p.relative_to(P)):hfile(p)for p in [trainer,original,trl,Path(__file__)]})
 write(R/'checks/binding.json',z);print('confirmed exact D1 layout',len(m),tokens,len(cut))
if __name__=='__main__':main()
