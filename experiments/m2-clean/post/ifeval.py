"""Reference implementation and independent instruction-by-instruction invocation of locked validators."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
import strict
def run():
 guard();val=strict.get()
 source=protocol()['inference']['panels']['data']['IFEval']
 assert file(source['path'])==source['sha256']
 data=list(rows(source['path']));assert len(data)==541
 obs={};dec=read(V/'decoded.json')
 for model in MODELS:
  assert file(O/'gen'/f'{model}.jsonl')==dec['panels'][model]['sha256']
  all_results=[];manuals=[];buckets=collections.defaultdict(list)
  for j,t in enumerate(results_by(model,'IFEval')):
   item=data[j];txt=t['text']
   assert t['index']==j and th(item['prompt'])==t['question_sha256'] and t['output_sha256']==th(txt)
   official=val.score_assistant('IFEval',item,txt)
   random.seed(val.SEED)
   m=[]
   for tag,kw in zip(item['instruction_id_list'],item['kwargs'],strict=True):
    ins=val.ie.instructions_registry.INSTRUCTION_DICT[tag](tag)
    ins.build_description(**kw)
    args=ins.get_instruction_args() or {}
    if 'prompt'in args:ins.build_description(prompt=item['prompt'])
    result=bool(txt.strip()) and bool(ins.check_following(txt))
    buckets[tag].append(result);m.append(result)
   assert official['constraint_results']==m and bool(official['ok'])==all(m)
   manuals.extend(m)
   all_results.append(dict(key=t['key'],index=j,output=t['output_sha256'],source=item['key'],ok=bool(official['ok']),
        n=len(m),passed=sum(m),strict=m,tags=item['instruction_id_list']))
  assert len(all_results)==541 and len(manuals)==834
  p=O/'ifeval'/f'{model}.jsonl';save_rows(p,all_results)
  a=sum(x['ok']for x in all_results);b=sum(manuals)
  assert a==sum(x['passed']==x['n']for x in all_results)
  assert b==sum(sum(v)for v in buckets.values())
  obs[model]=dict(prompts=a,prompt_n=541,strict=a/541,constraints=b,constraint_n=834,strict_instruction=b/834,
    sha256=file(p),by_type={k:[sum(v),len(v)]for k,v in buckets.items()})
  print(model,a,'/541',b,'/834',flush=True)
 dump(V/'ifeval.json',dict(models=obs,reference='test_instruction_following_strict',pin=file(B1/'validator-lock.json'),agreement=2*834))
if __name__=='__main__':run()
