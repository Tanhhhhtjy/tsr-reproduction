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
 from tokenizers import Tokenizer
 data=read(R/'inputs/layouts.json');mapping=read(R/'inputs/mapping.json');pick=read(G/'rows.json')
 assert set(data)==set(mapping)==set(pick)-set(read(O/'checks/withdrawn.json'))
 assert not set(data)&set(read(G/'checks/withdrawn.json'))
 trainer=C/'scripts/run_dpo.py';original=C/'src/alignment/data.py';trl=B/'env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
 chat=fn(original,'apply_chat_template',dict(is_openai_format=fn(original,'is_openai_format',{})))
 tokenize=fn(trainer,'_tokenize_row_with_bos',dict(_orig_tokenize_row=fn(trl,'tokenize_row',{})))
 toks=[AutoTokenizer.from_pretrained(M/z,local_files_only=True,trust_remote_code=False) for z in A]
 t=toks[1]
 assert len({hfile(M/z/'tokenizer.json') for z in A})==1
 assert all((u.bos_token_id,u.eos_token_id,u.pad_token_id)==(128000,128001,128001) and u.chat_template==t.chat_template for u in toks)
 enc=Tokenizer.from_file(str(M/'Mf1/tokenizer.json'))
 alg=lambda z:enc.encode(z,add_special_tokens=False).ids
 frame=read(J/'private/initial.json');txt={}
 for role,name in [('B','future'),('H','chosen')]:
  raw=read(B/'run/data/iter1'/('1_'+name+'_judgement.json'))
  for i in data:
   src=raw[int(i)]
   assert digest(src['prompt'])==mapping[i]['prompt']
   for y in src['responses']:txt[i,digest(y)]=y
  del raw
 hist=collections.defaultdict(list)
 for item in map(json.loads,open(B/'run/data/iter1/D1/train.json')):hist[(item['prompt'],digest(item['chosen'][-1]['content']))].append(item['chosen'][:-1])
 prev=[norm(json.loads(row)['prompt']).split() for row in open(B/'run/data/iter0/D2/train.json')]
 prevsets=[set(tuple(w[k:k+5]) for k in range(len(w)-4)) for w in prev]
 n=slots=0
 for i,item in data.items():
  ix=mapping[i];q=frame[i]['q'];contexts=hist[(q,ix['selectedH'])];assert len(contexts)==1
  ctx=contexts[0];w=norm(q).split();cur=set(tuple(w[k:k+5]) for k in range(len(w)-4))
  overlap=[j for j,o in enumerate(prevsets) if w==prev[j] or (cur and o and len(cur&o)/len(cur|o)>=.8)]
  assert ix['early_match']==overlap
  assert len(item['prefix'])<=513 and item['prefix'][0]==128000 and item['cap']<=2048
  expected=[(z['answer'],k,z['slot']) for k in 'BH' for z in pick[i][k] if z['reason']=='eligible' and z['score']==5]
  assert [t for t,k,l in expected]==[z['answer'] for z in ix['slots']]
  assert list(dict.fromkeys(t for t,k,l in expected))==[r['answer'] for r in item['candidates']]
  slots+=len(expected)
  for rec in item['candidates']:
   y=txt[i,rec['answer']]
   assert len(y)==rec['L']<=2500
   msgs=ctx+[dict(role='assistant',content=y)]
   z=chat(dict(prompt=q,chosen=msgs,rejected=msgs),t,'dpo',False)
   features={k:z['text_'+k] for k in ('prompt','chosen','rejected')}
   v=tokenize(features,t,512,None,False)
   px,sy=v['prompt_input_ids'],v['chosen_input_ids']
   assert px==item['prefix'] and sy[:2048-len(px)]==rec['suffix']
   assert [128000]+alg('<|system|>\n'+ctx[0]['content']+'<|end_of_text|>\n<|user|>\n'+q+'<|end_of_text|>\n')[-512:]==px
   assert alg('<|assistant|>\n'+y+'<|end_of_text|>\n')+[128001]==sy
   n+=1
 assert n==read(R/'checks/stats.json')['answers']
 info=dict(passed=True,questions=len(data),slots=slots,checked=n,native_preprocessing=True,pad_eos_id=128001,hashes={str(p.relative_to(P)):hfile(p)for p in [trainer,original,trl,R/'inputs/layouts.json',R/'inputs/mapping.json',Path(__file__)]})
 write(R/'checks/binding.json',info)
 print('native and separate tokenizer passed',len(data),slots,n)
if __name__=='__main__':main()
