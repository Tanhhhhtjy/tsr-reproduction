"""CPU reconstruction from terminal token IDs, includes a separate backend tokenizer decode."""
from pathlib import Path
import sys,hashlib,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def run():
 guard();eligible('student')
 from transformers import AutoTokenizer
 tk=AutoTokenizer.from_pretrained(LM,local_files_only=True,trust_remote_code=False)
 assert tk.all_special_ids==[128000,128001]
 tasks=load_tasks();system=read(F/'system.json')['system'];idx={}
 for q in tasks:
  assert th(q['q'])==q['sha256']
  messages=[dict(role='system',content=system),dict(role='user',content=q['q'])]
  no_bos=tk.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
  assert [tk.bos_token_id]+no_bos==q['prompt']
  n=len(q['prompt'])
  idx[q['key']]=hashlib.sha256(struct.pack('<'+'i'*n,*q['prompt'])+b'\1'*n).hexdigest()
 assert len(idx)==1600
 totals={};fingerprints=collections.Counter()
 for model in MODELS:
  current=index_rows(model)
  assert set(current)==set(idx)
  texts=[];details=collections.defaultdict(list);tokens=0
  for task in tasks:
   q=task['key'];v=current[q];ids=v['ids'];n=len(task['prompt'])
   assert idx[q]==v['input_hash']and n==v['physical']==v['visible']and task['cap']==v['cap']
   assert not v['scores']and v['kind']=='student' and v['kv_capacity']>=n+v['cap']
   assert min(ids)>=0 and max(ids)<128256
   text=tk.decode(ids,skip_special_tokens=True,clean_up_tokenization_spaces=False)
   manual=tk.backend_tokenizer.decode([t for t in ids if t not in {128000,128001}],skip_special_tokens=False)
   assert text==manual
   row=dict(actor=model,key=q,dataset=task['dataset'],index=task['index'],kind=task['kind'],question_sha256=task['sha256'],
      output_sha256=th(text),text=text,chars=len(text),token_count=len(ids),eos=ids[-1]==128001,stop=v['stop'],receipt=v['receipt'],
      compliant=sc.compliant(text,v['stop']),tokens_sha256=v['id_sha'])
   details[task['dataset']].append(row);texts.append(row);tokens+=len(ids);fingerprints[row['output_sha256']]+=1
  path=O/'gen'/f'{model}.jsonl'
  save_rows(path,texts)
  volumes={}
  for cat,z in details.items():
   vol=sc.volumes(z);second.same(vol,second.volumes(z))
   vol.update(n_over=sum(a['chars']>2500 for a in z),n_truncated=sum(not a['eos']for a in z),n_empty=sum(not a['text'].strip()for a in z),
      n_valid=sum(a['compliant']for a in z),generated_tokens=sum(a['token_count']for a in z),
      chars_total=sum(a['chars']for a in z))
   volumes[cat]=vol
  totals[model]=dict(sha256=file(path),counts=volumes,tokens=tokens,weight_sha256=model_pin(model))
  print(model,'output_count',len(texts),'tokens',tokens)
 assert sum(z['tokens']for z in totals.values())==eligible('student')['ntokens']
 dump(V/'decoded.json',dict(all_match=True,panels=totals,n=3200,unique_texts=len(fingerprints),source=file(seal_path('student'))))
if __name__=='__main__':run()
