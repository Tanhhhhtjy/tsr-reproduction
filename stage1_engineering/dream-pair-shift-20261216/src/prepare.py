"""Bind the actual recorded D1 pair only. No target answer selected by outcome."""
from pathlib import Path
import sys,collections,json,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from tokenizers import Tokenizer
sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from lex import lexical
def load():
 pins={}
 for source,key in [(J,'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26'),(L,'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'),(O,'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')]:
  assert hfile(source/'SHA256SUMS')==key
  for line in (source/'SHA256SUMS').read_text().splitlines():
   a,t=line.split('  ',1);assert hfile(source/t)==a,t
  pins[str((source/'SHA256SUMS').relative_to(P))]=key
 data=read(L/'checks/assets.json')['files'];assets={}
 for role,k in zip(A,[144,123]):
  m=M/role;d=read(m/'.done.json');assert d['global_step']==k
  for f,z in data.items():
   p=P/f
   if p.parent==m:
    assert hfile(p)==z[0]==d['files'][p.name] and [p.stat().st_size,p.stat().st_mtime_ns]==z[1:]
    assets[f]=z
 assert len(assets)==20
 write(R/'checks/assets.json',dict(files=assets,steps=[144,123],pinned=pins,verified=True))
 run=B/'run';lst=run/'data/iter1/D1/train.json';f=read(lst.parent/'complete.json')
 assert hfile(lst)==f['sha256']==read(L/'protocol.json')['pins'][str(lst.relative_to(P))]
 rows=list(map(json.loads,lst.open()));assert len(rows)==f['rows']==3965
 logs=(run/'logs/Mf1.log').read_text()
 req=['Decontaminated 0 (0.00%)','Num examples = 3,965','Total optimization steps = 123','Total train batch size (w. parallel, distributed & accumulation) = 32','beta=0.1,','loss_type=sigmoid,','label_smoothing=0.0,','f_divergence_type=FDivergenceType.REVERSE_KL','reference_free=False','max_length=2048','max_prompt_length=512','per_device_train_batch_size=1','use_weighting=False']
 assert all(k in logs for k in req),[k for k in req if k not in logs]
 meta=read(run/'logs/Mf1.json');assert meta['argv'][-1]==str(run/'configs/Mf1.yaml') and meta['exit']==0
 cfg=(run/'configs/Mf1.yaml').read_text()
 assert 'model_name_or_path: '+str(M/'M1') in cfg and str(lst.parent) in cfg and 'dataloader_drop_last: true'in cfg
 write(R/'checks/run.json',dict(step=123,rows=len(rows),verified_strings=req,configured_reference='M1',beta=.1,max_unseen_if_no_repeats=len(rows)-123*32,run_id=meta['run_id'],prior={str(p.relative_to(P)):hfile(p)for p in [lst,run/'logs/Mf1.json',run/'logs/Mf1.log',run/'configs/Mf1.yaml',run/'models/Mf1/train_results.json',E/'judge-self-loop-20261214/run/bin/lex.py']}))
 return rows
def go():
 rows=load()
 m=read(L/'inputs/mapping.json')
 safe=set(read(J/'checks/safe.json')['allow']);deny=set(read(J/'private/deny.json'))
 frame=read(J/'private/initial.json');screen=read(J/'checks/intake.json');a=read(L/'inputs/layouts.json')
 assert safe>=set(m) and not set(m).intersection(set(read(G/'checks/withdrawn.json'))|set(read(O/'checks/withdrawn.json')))
 assert not read(J/'checks/final-veto.json')['topics']
 tok=Tokenizer.from_file(str(M/'M1/tokenizer.json'))
 enc=lambda s:tok.encode(s,add_special_tokens=False).ids
 raw={};mapping={};blocked={};check={};count=collections.Counter()
 for i,z in m.items():
  t=frame[i];q=t['q'];assert digest(q)==z['prompt'] and digest(t['H'])==z['selectedH']
  if 'R' not in t:
   assert screen[i]['R_markup']
   blocked[i]='previously excluded markup';continue
  assert screen[i]['R_locked']==digest(t['R']) and not screen[i]['R_markup']
  match=[ix for ix,r in enumerate(rows) if r['prompt']==q and r['chosen'][-1]['content']==t['H']and r['rejected'][-1]['content']==t['R']]
  assert len(match)==1
  train=rows[match[0]];ctx=train['chosen'][:-1]
  assert train['rejected'][:-1]==ctx and ctx[-1]['content']==q
  px=enc('<|system|>\n'+ctx[0]['content']+'<|end_of_text|>\n<|user|>\n'+q+'<|end_of_text|>\n')
  prefix=[128000]+px[-512:];assert prefix==a[i]['prefix']
  checks={k:lexical(q,t[k])for k in 'HR'};check[i]=checks
  if any(v['denied'] or v['historical'] for v in checks.values()) or any(digest(t[k]) in deny or any(b in t[k] for b in ('<|','|>','<<<','>>>','\0'))for k in ('q','H','R')):
   blocked[i]='safety';continue
  candidates=[]
  for k in ('H','R'):
   y=t[k];yy=enc('<|assistant|>\n'+y+'<|end_of_text|>\n')+[128001]
   assert yy[-3:]==[128001,198,128001] and y.strip() and digest(y)==screen[i]['hashes'][k]
   candidates.append(dict(answer=digest(y),L=len(y),suffix=yy[:2048-len(prefix)],length=len(yy)))
  chosen,rej=candidates;assert chosen['answer']!=rej['answer']
  assert next(s for s in a[i]['candidates']if s['answer']==chosen['answer'])['suffix']==chosen['suffix']
  mx=len(prefix)+max(len(v['suffix'])for v in candidates)
  cut=any(len(v['suffix'])<v['length']for v in candidates)
  raw[i]=dict(prefix=prefix,cap=mx,candidates=candidates)
  mapping[i]=dict(H=chosen['answer'],R=rej['answer'],q=digest(q),raw_index_zero_based=match[0],source=screen[i]['R_source'],H_length=chosen['L'],R_length=rej['L'],Hn=len(chosen['suffix']),Rn=len(rej['suffix']),early=z['early_match'],prompt_cut=len(px)>512,answer_cut=cut)
  count.update(dict(questions=1,answers=2,inferred=sum(len(v['suffix'])for v in candidates),cut_answer=cut,cut_prompt=len(px)>512,R_over_2500=rej['L']>2500,early=bool(z['early_match']),late_duplicate=z['count_late']>1))
 assert len(raw)==139 and len(blocked)==1
 for k,b in [('inputs/layouts',raw),('inputs/mapping',mapping),('checks/withdrawn',blocked),('checks/screen',check),('checks/stats',dict(counts=count,maxlen=max(x['cap']for x in raw.values())))]:
  write(R/(k+'.json'),b)
 print('Prepared',count,len(blocked))
if __name__=='__main__':go()
