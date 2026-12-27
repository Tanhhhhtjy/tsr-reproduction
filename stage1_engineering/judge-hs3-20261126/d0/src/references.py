import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
import pyarrow.parquet as pq
sys.path.extend(map(str,[ENG/'judge-b1-20261123/src',ENG/'judge-causal-mask-20261122/work']))
from common import turns
from corpus import collect

def run():
 registry=collections.defaultdict(set);answers=collections.defaultdict(set);manifest=[]
 previous=load(ENG/'judge-independent-20261126/checks/reference-corpora.json')['files']
 audited={v['name']:v for v in load(ENG/'judge-b1-20261123/audit.json')['corpora']}
 def doc(text,source):
  if norm(text):registry[norm(text)].add(source)
 def answer(text,source):
  if isinstance(text,list):
   for t in text:answer(t,source)
  elif isinstance(text,str) and norm(text):answers[sha(norm(text).encode())].add(source)
 def rawhist(text,source):
  doc(text,source)
  for v in views(turns(text)):registry[v].add(source)
 def record(p,label,count,h):
  manifest.append(dict(file=str(p),label=label,rows=count,sha256=h))
 for name,p,h,rr in collect():
  if not (name.startswith('TSR/') or name in ('IFEval','GSM8K','AlpacaEval')):continue
  assert audited[name]['sha256']==h and len(rr)==audited[name]['count']
  for _,t in rr:doc(t,name)
  if name.startswith('TSR/'):
   with open(p) as f:
    for x in map(json.loads,f):
     answer(x.get('chosen'),name)
     for v in x.get('messages',[]):
      if v['role']=='user':doc(v['content'],name)
      if v['role']=='assistant':answer(v['content'],name)
     if name.endswith('eft_train.jsonl'):
      m=re.search(r'<response>(.*?)</response>',x['prompt'],re.S)
      if m:answer(m[1],name)
  if name=='GSM8K':
   for v in pq.read_table(p,columns=['answer'])['answer'].to_pylist():answer(v,name)
   tr=Path(p).with_name('train-00000-of-00001.parquet');hh=sh(tr);assert hh==tr.resolve().name
   rows=pq.read_table(tr,columns=['question','answer']).to_pylist()
   for r in rows:doc(r['question'],'GSM8K/train');answer(r['answer'],'GSM8K/train')
   record(tr,'GSM8K/train',len(rows),hh)
  record(p,name,len(rr),h)
 p=ENG/'judge-b1-20261123/sources/preference.jsonl.gz';h=sh(p);assert previous[str(p)]==h
 sp=ENG/'judge-b1-20261123/schedule.json';assert sh(sp)=='40418f9aadbf28bd4315ad89f036f5f297c5d01ab5f648acd57c35afe0ce1069'
 keep=set(load(sp)['validation_direct']);assert len(keep)==290
 with gzip.open(p,'rt') as f:
  for i,s in enumerate(f):
   if i in keep:
    r=json.loads(s);rawhist(r['prompt'],'HS2-290')
    for k in ('response_1','response_2'):answer(r[k],'HS2-290')
 record(p,'HS2-290',290,h)
 p=ENG/'judge-independent-20261126/holdout.json';h=sh(p);assert h==load(p.parent/'checks/stage0.json')['holdout_sha256']
 rows=load(p)['rows'];assert len(rows)==400
 for r in rows:
  rawhist(r['prompt'],'HH-400')
  for k in ('response_1','response_2'):answer(r[k],'HH-400')
 record(p,'HH-400',400,h)
 for raw,h in previous.items():
  p=Path(raw)
  if not (re.search(r'(?:judgement|model_outputs)\.json(?:\.gz)?$',p.name) or p in (ENG/'judge-stage1-20261119/formal/holdout.json',ROOT/'analysis/judge-lc-posthoc-20261120/full-rows.json')):continue
  assert sh(p)==h
  with (gzip.open(p,'rt') if p.suffix=='.gz' else p.open()) as f:rows=json.load(f)
  if isinstance(rows,dict):rows=rows['rows']
  source='TSR/archived_or_rebuilt'
  for r in rows:
   text=r.get('prompt',r.get('instruction'))
   assert isinstance(text,str);doc(text,source)
   for field in ('responses','rejected','output'):answer(r.get(field),source)
   for v in r.get('candidates',[]):answer(v['text'],source)
  record(p,source,len(rows),h)
 assert {v['label'] for v in manifest}>={'HS2-290','HH-400','GSM8K','GSM8K/train','IFEval',*(f'TSR/qa{i}.jsonl' for i in range(1,5))}
 for name,d in [('prompts',registry),('answers',answers)]:
  with gzip.open(OUT/'withheld'/f'reference-{name}.jsonl.gz','wt',encoding='utf8') as f:
   for text,labels in sorted(d.items()):f.write(json.dumps([text,sorted(labels)],ensure_ascii=False)+'\n')
 save('metadata/reference-registry.json',dict(sources=manifest,distinct_prompt_views=len(registry),distinct_answer_hashes=len(answers),HS2_schedule_sha256=sh(sp),old_manifest_sha256=sh(ENG/'judge-independent-20261126/checks/reference-corpora.json')))
if __name__=='__main__':run()
