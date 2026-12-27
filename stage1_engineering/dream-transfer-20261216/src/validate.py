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
 d=read(R/'inputs/layouts.json');m=read(R/'inputs/mapping.json')
 trainer=C/'scripts/run_dpo.py';original=C/'src/alignment/data.py';trl=B/'env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
 chat=fn(original,'apply_chat_template',dict(is_openai_format=fn(original,'is_openai_format',{})))
 tokenize=fn(trainer,'_tokenize_row_with_bos',dict(_orig_tokenize_row=fn(trl,'tokenize_row',{})))
 t=AutoTokenizer.from_pretrained(M/'M1',local_files_only=True,trust_remote_code=False)
 encoder=Tokenizer.from_file(str(M/'M1/tokenizer.json'))
 enc=lambda s:encoder.encode(s,add_special_tokens=False).ids
 sysmsg=next(json.loads(z)['chosen'][0]for z in (B/'run/data/iter1/D1/train.json').open())
 prior=read(J/'private/initial.json');tasks=read(U/'inputs/questions.json')
 raw=read(U/'run/slots.json');allowed={z['id'] for z in read(U/'inputs/judge.json')}
 assert not allowed&set(read(U/'checks/restricted.json')['case_ids'])
 jobs={j['id']:j for j in read(U/'inputs/judge.json')};assert len(allowed)==557
 sys.path.insert(0,str(F/'src'))
 from score_validation import extract_score
 ranked={v['id']:extract_score([v['text']])[0]for v in read(U/'raw/judge.json')['rows']}
 omitted=read(R/'checks/withdrawn.json')
 assert set(m).isdisjoint(omitted) and set(m)|set(omitted)==set(read(E/'dream-check-20261215/inputs/frame.json'))|{str(10000+j)for j in range(32)}
 prev=[named(prior[k]['q'])for k in read(L/'inputs/mapping.json')]
 priorData=[named(json.loads(x)['prompt'])for x in (B/'run/data/iter0/D2/train.json').open()]
 n=0;views=0;slots=0;nonempty=0;reviewed=[]
 for i,row in m.items():
  fields={}
  if row['panel']=='old':
   case=prior[i];q=case['q']
   fields['archive']=[(k,case[k]) for k in 'BSH']
   assert i in read(J/'checks/safe.json')['allow']
  else:
   position=int(i)-10000;question=tasks[position];q=question['q']
   assert row['canonical']==question['id']
   for name in ('base','forward','reverse'):
    tab=sorted((x for x in raw if x['id']==row['canonical'] and x['arm']==name),key=lambda x:x['slot'])
    fs=[r['ref'] for r in tab if r['reason']==None and r['ref'] in allowed]
    assert all(ranked[k] and jobs[k]['q']==q for k in fs)
    fields[name]=[(k,jobs[k]['answer'])for k in fs if ranked[k]==5]
  views+=len(fields)
  assert digest(q)==row['question'] and set(fields)==set(row['arms'])
  subject=named(q)
  assert not any(same(r,subject) for r in prev+reviewed)
  assert row['early']==[j for j,t0 in enumerate(priorData) if same(t0,subject)]
  reviewed.append(subject)
  text={}
  for label,z in fields.items():
   nonempty+=int(bool(z))
   assert [(r['name'],r['answer'],r['L'])for r in row['arms'][label]]==[(a,digest(y),len(y))for a,y in z]
   for _,y in z:text[digest(y)]=y;slots+=1
  if not text:assert i not in d;continue
  layout=d[i];assert set(text)=={r['answer']for r in layout['candidates']}
  for z in layout['candidates']:
   y=text[z['answer']]
   msgs=[sysmsg,dict(role='user',content=q),dict(role='assistant',content=y)]
   job=chat(dict(prompt=q,chosen=msgs,rejected=msgs),t,'dpo',False)
   out=tokenize({k:job['text_'+k]for k in ('prompt','chosen','rejected')},t,512,None,False)
   assert layout['prefix']==[128000]+enc('<|system|>\n'+sysmsg['content']+'<|end_of_text|>\n<|user|>\n'+q+'<|end_of_text|>\n')[-512:]==out['prompt_input_ids']
   assert z['suffix']==enc('<|assistant|>\n'+y+'<|end_of_text|>\n')+[128001]==out['chosen_input_ids']
   assert len(layout['prefix'])+len(z['suffix'])<=layout['cap']<=2048
   n+=1
 s=read(R/'checks/stats.json')
 assert n==s['answers'] and slots==s['slot'] and len(d)==s['n']
 z=dict(questions=len(m),views=views,active=nonempty,slots=slots,n=n,passed=True,pins={str(k.relative_to(P)):hfile(k)for k in [trainer,original,trl,Path(__file__),F/'src/score_validation.py',B/'run/data/iter0/D2/train.json',B/'run/data/iter1/D1/train.json']})
 write(R/'checks/binding.json',z);print(n,views,nonempty)
if __name__=='__main__':main()
