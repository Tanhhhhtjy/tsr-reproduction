"""Generate token plans and disjoint eval prompts. No scoring, loading solutions or model weights."""
from pathlib import Path
import sys,unicodedata,re,ast,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
def canonical(t):
 return ' '.join(unicodedata.normalize('NFKC',t).casefold().split())
def keytext(t):
 return ''.join(c for c in canonical(t) if c.isalnum())
def source_system():
 d=read(pin(F/'system.json'));s=d['system']
 assert d['sha256']==th(s)=='827c77e9f0bc8cd0307fdd0d9d1ae4f2a7b8f93628acacdf3494e7cb6cd680b7'
 v=ast.parse((P/'tsr-reproduction/tsr/self_generate_vllm_all_generate.py').read_text())
 assert any(isinstance(z,ast.Constant) and z.value==s for z in ast.walk(v))
 return s
def schedule(n,seed):
 indices=list(range(n));random.Random(seed).shuffle(indices)
 return [[indices[h:h+2] for h in range(i,min(i+8,n),2)]for i in range(0,n,8)]
def message(tk,q,system):
 m=[{'role':'system','content':system},{'role':'user','content':q}]
 p=tk.apply_chat_template(m,tokenize=False,add_generation_prompt=True)
 enc=tk.encode(p)
 assert enc[0]==tk.bos_token_id and enc.count(tk.bos_token_id)==1
 assert enc[1:]==tk.encode(p,add_special_tokens=False) and enc.count(tk.eos_token_id)==2
 return p,enc,m
def answer(tk,c,v):
 chat,ids,ms=c;a=v.strip();assert a and tk.eos_token not in a
 canonical=tk.apply_chat_template(ms+[{'role':'assistant','content':a}],tokenize=False,add_generation_prompt=False)
 assert canonical.rstrip()==chat+a+tk.eos_token
 suffix=tk.encode(a,add_special_tokens=False)
 assert tk.decode(suffix,clean_up_tokenization_spaces=False)==a
 assert not set(tk.all_special_ids).intersection(suffix)
 result=suffix+[tk.eos_token_id]
 assert len(result)>1 and result[-1]==128001 and result.count(tk.eos_token_id)==1
 assert len(ids)+len(result)<=2560,('length',len(ids),len(result))
 return result
def train(tk,system):
 lock=read(K/'training-lock.json')
 for p,h in lock['training'].items():assert file(D/p)==h
 receipt={}
 for a in (5,):
  pairs=list(rows(F/f'arm-{a}.jsonl'));n=len(pairs);assert n==lock['stats'][str(a)]['n']
  rec=[];lens=[];types=[[],[]]
  for row in pairs:
   assert set(row)=={'uid','user','positive','negative'}
   ctx=message(tk,row['user'],system)
   pos=answer(tk,ctx,row['positive']);neg=answer(tk,ctx,row['negative'])
   for i,seq in enumerate((pos,neg)):
    nfull=len(ctx[1])+len(seq);lens.append(nfull);types[i].append(nfull)
   rec.append({'uid':row['uid'],'prompt':ctx[1],'positive':pos,'negative':neg})
  assert rec==list(rows(F/f'tokens-{a}.jsonl'))
  plans={str(seed):schedule(n,seed)for seed in [42,43]}
  for plan in plans.values():
   assert sorted(sum(sum(plan,[]),[]))==list(range(n)) and len(plan)==math.ceil(n/8)
   assert all(1<=len(mini)<=2 for block in plan for mini in block)
  assert read(F/f'schedule-{a}.json')==plans and file(F/f'schedule-{a}.json')==file(OLD/'inputs/schedule-2.json')=='0743c1bdfd505f78b4981c704a608d03235595c6ccffe48f2df4a7baccedaaf8'
  receipt[a]=dict(rows=n,sequences=len(lens),max_length=max(lens),max_chosen=max(types[0]),max_rejected=max(types[1]),
    raw_tokens=sum(lens),answer_tokens=sum(len(t[v])for t in rec for v in ('positive','negative')),
    terminal_supervised=len(lens),truncated=0,tail=n%8 or 8,steps=math.ceil(n/8),warmup_steps=math.ceil(.10*math.ceil(n/8)),
    trailing_eos_newline_supervised=0,input_sha256=file(F/f'tokens-{a}.jsonl'),plan=file(F/f'schedule-{a}.json'))
  print('tokenized',a,n,max(lens),'tail',n%8 or 8,flush=True)
 return receipt
def evaluation(tk,system):
 import pyarrow.parquet as pq
 source=read(pin(SS/'inputs/conversation.json'))['source']
 for d in source.values():assert file(d['path'])==d['sha256']
 roots={x['root']:x['kind'] for x in read(pin(DY/'run/questions-measured.json'))}
 assert len(roots)==459
 records=[x for x in read(pin(DY/'inputs/questions.json')) if x['id']in roots]
 assert collections.Counter(x['kind']for x in records)==dict(concept=219,plan=200,creative=40)
 assert all(x['kind']==roots[x['id']] and th(x['q'])==x['sha256']for x in records)
 ifsrc=list(rows(source['IFEval']['path']))
 gs=pq.read_table(source['GSM8K']['path'],columns=['question'],use_threads=False)['question'].to_pylist()
 assert len(ifsrc)==541 and len(gs)==1319
 gidx=sorted(range(len(gs)),key=lambda i:th(f'gen-guard:20261123:GSM8K:{i}'))[200:800]
 ga=[x for x in read(pin(SS/'inputs/A.json')) if x['task']=='GSM8K']
 assert [x['index']for x in ga]==gidx and all(g['q']==gs[g['index']]for g in ga)
 data={'open':[(x['id'],x['q'],x['kind'])for x in records],'IFEval':[(i,v['prompt'],'strict')for i,v in enumerate(ifsrc)],'GSM8K':[(i,gs[i],'numeric')for i in gidx]}
 cap={'open':1024,'IFEval':2048,'GSM8K':1024}
 pool=[r['question']for r in rows(pin(Q))]
 selected=[r['user']for r in rows(F/'arm-5.jsonl')];assert len(set(selected))==338 and set(selected)<set(pool)
 allq={'train768':pool,'selected338':selected,**{k:[t[1] for t in v] for k,v in data.items()}}
 overlaps={}
 for which,fn in (('exact',lambda s:s),('nfkc_case_space',canonical),('alphanumeric',keytext)):
  sets={k:{th(fn(q))for q in qs}for k,qs in allq.items()}
  z={a+'__'+b:len(sets[a]&sets[b]) for a,b in itertools.combinations(sets,2) if {a,b}!={'train768','selected338'}}
  overlaps[which]={'within':{k:len(v)for k,v in sets.items()},'cross':z}
  assert not any(z.values()),(which,z)
 tasks=[];summary={}
 for name,base in data.items():
  st=len(tasks)
  for rank,(src,q,kind)in enumerate(base):
   ids=message(tk,q,system)[1]
   tasks.append(dict(key=f'{name}-{rank:04d}',dataset=name,index=src,kind=kind,q=q,sha256=th(q),prompt=ids,cap=cap[name]))
  sub=tasks[st:];summary[name]=dict(count=len(sub),prompt_max=max(len(t['prompt'])for t in sub),cap=cap[name],
       max_total=max(len(t['prompt'])+t['cap']for t in sub),digest=sig([t['sha256']for t in sub]))
 assert len(tasks)==1600==len({r['key']for r in tasks})
 assert max(len(r['prompt'])+r['cap']for r in tasks)<=8192
 save_rows(F/'eval.jsonl',tasks)
 assert file(F/'eval.jsonl')==file(OLD/'inputs/eval.jsonl')=='1ab6044540567f4208a7688209de85635d9733d106ef03718b334ac6c5870f15'
 return dict(panels=summary,overlap=overlaps,questions_hash=file(F/'eval.jsonl'),data=source,
    gsm_order='gen-guard:20261123:GSM8K:<i> sha256 ascending [200:800], exact SelfSelect A',fresh_kinds=dict(collections.Counter(roots.values())),
    ifeval_constraints=sum(len(r['instruction_id_list'])for r in ifsrc))
def main():
 cpu();guard()
 from transformers import AutoTokenizer
 tk=AutoTokenizer.from_pretrained(LM,local_files_only=True,trust_remote_code=False)
 assert (tk.bos_token_id,tk.eos_token_id,tk.pad_token_id)==(128000,128001,128001)
 s=source_system()
 tr=train(tk,s);evals=evaluation(tk,s)
 dump(K/'lengths.json',dict(training=tr,evaluation=evals,system=th(s),tokenizer=file(LM/'tokenizer.json')))
 print(js(evals['panels']),evals['overlap'])
if __name__=='__main__':main()
