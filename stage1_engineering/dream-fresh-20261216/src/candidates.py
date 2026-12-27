"""Seal eligibility before selection. No ranking from withdrawn nor missing answers."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
from seats import pack,ballots,files
from independent import inspect,prompt
from transformers import AutoTokenizer
from statistics import median
sys.path.insert(0,str(F/'src'))
from score_validation import extract_score
def load_raw(tasks):
 qs,proof,_,_=inspect(tasks)
 for key in tasks:
  doc=read(receipt(key))
  assert doc['model']==str(models[key].relative_to(P))
  assert doc['vllm']=='0.6.4.post1' and doc['source']==hfile(R/'src/worker.py')
  assert doc['n']>0
 return {s['id']:s for s in qs},proof
def phase(stage,idxs):
 if stage=='chat':arms=[a for a in A if a[1] in idxs]
 else:arms=[a for a in J if a[1] in idxs]
 qs,proof=load_raw(arms)
 if stage=='eval':
  lookup={v['id']:v['root'] for v in read(R/'inputs/judge.json')}
  assert hfile(R/'inputs/judge.json')==read(R/'checks/safety.json')['jobs_hash']
 seen={};allrows=[];flags={};inspectable={};immediate=set();uniq={};triggers=collections.Counter()
 for shard in arms:
  arm=shard[0]
  for i,row in enumerate(read(receipt(shard))['rows']):
   if stage=='chat':
    root=row['id'];key=sid(root,row['text'])
   else:
    key=row['id'];root=lookup[key]
   q=qs[root]['q'];y=row['text'];rawkey=digest(root+'\0'+y)
   if rawkey not in flags:flags[rawkey]=flag(q,y)
   tags=flags[rawkey]
   if tags['historical'] or tags['denied']:immediate.add(root)
   elif any(tags.values()):inspectable.setdefault(root,{})[rawkey]=dict(prompt=q,answer=y)
   triggers.update(k for k,v in tags.items() if v)
   rec=dict(root=root,key=key,scan_id=rawkey,shard=shard,n=i,arm=arm,slot=row['slot'],sha=row['output_hash'],chars=len(y),tokens=len(row['token_ids']),end=row['finish'],stop=row['stop'])
   if stage=='chat':
    why=failure(row)
    if why is None:
     if (arm,key) in seen:why='repeat'
     else:
      seen[(arm,key)]=1
      uniq.setdefault(key,dict(root=root,id=key,q=q,answer=y))
    rec.update(excluded=why)
   else:
    sc,err=extract_score([y]);rec.update(score=sc,error=err)
   allrows.append(rec)
 print('CPU audit',arms,'rows',len(allrows),'flags',sum(map(len,inspectable.values())),'roots flagged',len(inspectable),'hard safety stops',len(immediate),flush=True)
 return dict(rows=allrows,eligible=uniq,flags=flags,flagged=inspectable,withdrawn=sorted(immediate),triggers=dict(triggers),proof=proof,source=hfile(Path(__file__)))
def prepare(group,stage,idxs):
 protocol();dd=phase(stage,idxs)
 if stage=='chat':assert len(dd['rows'])==1680*len(idxs)
 path=R/'private'/(group+'.json');write(path,dd)
 audit=dict(sha256=hfile(path),stage=stage,shards=idxs,engine=hfile(Path(__file__)))
 return pack(group,dd['flagged'],audit,limit=72)
def result(group):
 d=read(R/'private'/(group+'.json'));c=read(files(group)[1])
 assert c['bindings']['sha256']==hfile(R/'private'/(group+'.json'))
 assert all(hfile(receipt(a))==x['sha256'] for a,x in d['proof'].items())
 _,risk,_=ballots(group,d['flagged'],True)
 return d,set(d['withdrawn'])|risk
def release(groups):
 protocol();complete=read(R/'checks/gen-seal.json');assert set(complete)==set(A)
 subjects=read(R/'inputs/questions.json')
 tab=[];denied=set();entries={};src={};checked={};flags=0
 for g in groups:
  d,x=result(g);denied|=x;tab+=d['rows'];entries.update(d['eligible'])
  checked.update({k:v['sha256'] for k,v in d['proof'].items()})
  src[g]=hfile(files(g)[2]);flags+=sum(map(len,d['flagged'].values()))
 assert len(tab)==6720 and checked==complete
 assert set((x['root'],x['arm'],x['slot']) for x in tab)=={(q['id'],arm,i) for q in subjects for arm in ['h','b'] for i in range(7)}
 jobs=sorted((x for x in entries.values() if x['root'] not in denied),key=lambda s:digest('M1judge|'+s['id']))
 assert len(jobs)==len({x['key'] for x in tab if x['root'] not in denied and x['excluded'] is None})
 tok=AutoTokenizer.from_pretrained(M/'M1',trust_remote_code=False,local_files_only=True)
 sizes=[];identities=[]
 for x in jobs:
  assert len(x['answer'])<=2500 and x['answer'].strip() and x['id']==sid(x['root'],x['answer'])
  t=prompt(tok,'eval',x['q'],x['answer']);sizes.append(len(tok.encode(t)))
  identities.append(digest(t))
 assert len(jobs)>3 and max(sizes)+1024<=4096 and len(set(identities))==len(jobs)
 write(R/'run/slots.json',tab);write(R/'inputs/judge.json',jobs)
 d=dict(complete=True,checks=src,checked=checked,all=6720,soft_flags=flags,denied=sorted(denied),jobs_hash=hfile(R/'inputs/judge.json'),slots=hfile(R/'run/slots.json'),eligible_unique=len(jobs),judge_input_tokens=[min(sizes),median(sizes),max(sizes)],code=hfile(Path(__file__)))
 write(R/'checks/safety.json',d)
 print('GEN_SAFETY_RELEASE',len(tab),len(denied),len(jobs),d['judge_input_tokens'],flush=True)
 progress('READY_FOR_SELF_JUDGE',n=len(jobs),withdrawn=len(denied),gpu_seconds=read(R/'resource-ledger.json')['seconds'])
def seal_judges(groups):
 protocol();complete=read(R/'checks/judge-seal.json');assert set(complete)==set(J)
 safe1=read(R/'checks/safety.json')
 assert safe1['slots']==hfile(R/'run/slots.json') and safe1['jobs_hash']==hfile(R/'inputs/judge.json')
 jobs=read(R/'inputs/judge.json');tab=read(R/'run/slots.json')
 sources={};denied=set(safe1['denied']);scored={};checked={};records=[]
 for g in groups:
  d,rm=result(g);denied|=rm;sources[g]=hfile(files(g)[2])
  checked.update({k:v['sha256'] for k,v in d['proof'].items()})
  records+=d['rows'];scored.update({v['key']:v['score'] for v in d['rows']})
 assert len(scored)==len(jobs)==len(records) and set(scored)=={x['id'] for x in jobs} and checked==complete
 order={}
 for q in read(R/'inputs/questions.json'):
  root=q['id']
  if root in denied:continue
  order[root]={}
  for a in 'hb':
   valid=[x['key'] for x in sorted((y for y in tab if y['root']==root and y['arm']==a and y['excluded'] is None),key=lambda z:z['slot'])]
   sel,seq=sequence(a,root,valid,scored)
   assert set(seq)==set(valid) and len(seq)==len(set(seq))
   mx=scored[sel] if sel else None
   order[root][a]=dict(first=sel,maximum=mx,max_count=sum(scored[k]==mx for k in valid) if sel else 0,valid_scores=sum(scored[k] is not None for k in valid),order=seq)
 write(R/'run/scores.json',records);write(R/'run/order.json',order)
 info=dict(complete=True,prior=hfile(R/'checks/safety.json'),checked=checked,ratings=hfile(R/'run/scores.json'),sources=sources,scores=len(scored),parse_failures=sum(v is None for v in scored.values()),denied=sorted(denied),n=len(order),order=hfile(R/'run/order.json'),code=hfile(Path(__file__)))
 x=R/'checks/preblind.json'
 assert not any((R/'checks').glob('q*-pack.json')) or x.exists()
 write(x,dict(info,sealed=read(x)['sealed'] if x.exists() else utc()))
 print('SELF_JUDGE_AND_ORDER_SEALED',len(order),len(scored),info['parse_failures'],info['order'])
 progress('READY_BLIND_REVIEW',n=len(order),score_failures=info['parse_failures'],gpu_seconds=read(R/'resource-ledger.json')['seconds'])
if __name__=='__main__':
 op,*args=sys.argv[1:]
 if op=='prepare':prepare(*args)
 elif op=='release':release(args)
 elif op=='seal':seal_judges(args)
 elif op=='check':
  for g in args:
   d,rm=result(g);print('validated',g,len(d['rows']),len(rm))
 else:raise ValueError('unknown action')
