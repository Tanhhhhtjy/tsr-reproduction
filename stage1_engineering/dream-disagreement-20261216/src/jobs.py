from pathlib import Path
import sys,os,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from review import assign,collect
from transformers import AutoTokenizer

def gettoken(stage):
 return AutoTokenizer.from_pretrained(models[stage],local_files_only=True,trust_remote_code=False)
def serialize(t,q,system):
 return t.apply_chat_template([dict(role='system',content=system),dict(role='user',content=q)],tokenize=False,add_generation_prompt=True)
def stamp(a,jobs):
 cfg=protocol();lim=cfg[a]['max_tokens'];t=gettoken(a)
 jobs.sort(key=lambda j:digest(a+'|'+j['id']+'|'+j['slot']))
 order=[(j['id'],j['slot']) for j in jobs];assert len(set(order))==len(jobs)
 lay={};length=[]
 for j in jobs:
  s=serialize(t,j['q'],cfg['system'])
  ids=t.encode(s);length.append(len(ids));key=j['id']+'|'+j['slot']
  assert 0<len(ids)+lim<=cfg['limits']['layout']
  assert all(k not in j['q'] for k in ('<|','|>','\x00'))
  lay[key]=dict(prompt=digest(s),ids=digest(json.dumps(ids)),user=digest(j['q']),n=len(ids))
  expected={'<|system|>':1,'<|user|>':1,'<|assistant|>':1,'<|end_of_text|>':2}
  for k,c in expected.items():assert s.count(k)==c
 job=R/'inputs'/(a+'.json');layout=R/'checks'/(a+'-layouts.json')
 write(job,jobs);write(layout,lay)
 ok=R/'checks'/(a+'-allow.json')
 p=dict(safety_ok=True,protocol=hfile(R/'protocol.json'),screen=hfile(R/'checks/safe.json'),jobs=hfile(job),layouts=hfile(layout),n=len(jobs),nunique=len(set(j['q'] for j in jobs)),max_input=max(length),max_reserved=max(length)+lim,prefill=sum(length),preparer=hfile(Path(__file__)),utc=read(ok)['utc'] if ok.exists() else utc())
 if a.startswith('verify'):p['scratches']=hfile(R/'checks/scratch-safe.json')
 write(ok,p)
 print('layouts',a,len(jobs),p['nunique'],max(length),sum(length))
def start():
 spec=protocol()
 clean=read(R/'checks/safe.json')
 assert clean['passed']
 frame=read(R/'private/initial.json')
 for a in ['scratch','scratchF']:
  stamp(a,[dict(id=i,slot='solo',seed=seed(i,0),q=frame[i]['q']) for i in clean['allow']])
def sealed(a):
 c=protocol();x=read(receipt(a))
 assert x['protocol']==hfile(R/'protocol.json') and x['source']==hfile(R/'src/worker.py')
 assert x['n']==len(x['rows']) and x['model']==str(models[a].relative_to(P))
 assert hfile(receipt(a))==read(R/'checks'/(a+'-seal.json'))[a]
 k=read(R/'checks'/(a+'-allow.json'))
 assert k['jobs']==hfile(R/'inputs'/(a+'.json')) and k['n']==x['n']
 layouts=read(R/'checks'/(a+'-layouts.json'));rows=x['rows']
 for j,r in zip(read(R/'inputs'/(a+'.json')),rows,strict=True):
  assert all(j[k]==r[k] for k in ('id','slot','seed'))
  ref=layouts[j['id']+'|'+j['slot']]
  assert digest(json.dumps(r['prompt_ids']))==ref['ids'] and ref['prompt']==r['formatted_hash']
  assert digest(r['text'])==r['output_hash']
  assert len(r['token_ids'])<=c[a]['max_tokens'] and (r['finish']=='stop' or (r['finish']=='length' and len(r['token_ids'])==c[a]['max_tokens']))
 return rows
def review_scratch():
 c=protocol();deny=set(read(R/'private/deny.json'))
 q=read(R/'private/initial.json');ok=read(R/'checks/safe.json')['allow']
 notes={i:{} for i in ok};status={}
 cap=empty=0;blocked_ids=set();old_seen=collections.Counter()
 for a in ['scratch','scratchF']:
  for row in sealed(a):
   i=row['id'];body=row['text'];assert row['seed']==seed(i,0) and i in ok
   status[i+'|'+a]=flags=scan(q[i]['q'],body)
   if flags['denied'] or flags['historical'] or digest(body) in deny or digest(i+'\0'+body.strip()) in deny:blocked_ids.add(i)
   cap+=row['finish']=='length';empty+=not body.strip()
   if body.strip():
    k=digest(body)
    notes[i][k]=dict(prompt=q[i]['q'],answer=body)
    old_seen[(a,tuple(key for key,val in q[i].items() if val.strip()==body.strip()))]+=1
 write(R/'checks/scratch-screen.json',status)
 write(R/'checks/scratch-preexcluded.json',sorted(blocked_ids))
 for i in blocked_ids:notes.pop(i)
 p=assign('scratch',notes,c['panels']['scratch'],dict(scratch=hfile(receipt('scratch')),scratchF=hfile(receipt('scratchF')),approved=hfile(R/'checks/safe.json')))
 print('old exact',dict(old_seen),'length',cap,'empty',empty)
 progress('SCRATCH_INDEPENDENT_REVIEW',expected=p['total'],gpu_seconds=read(R/'resource-ledger.json')['seconds'])
def checkjobs():
 cfg=protocol();scr=read(R/'checks/safe.json');frame=read(R/'private/initial.json')
 _,bad,proof=collect('scratch',True)
 bad=sorted(set(bad)|set(read(R/'checks/scratch-preexcluded.json')))
 ok=sorted(set(scr['allow'])-set(bad),key=int)
 write(R/'checks/scratch-safe.json',dict(withheld=bad,n=len(ok),allow=ok,integrity=proof))
 for a in ['verify','verifyF']:
  prev={j['id']:j for j in sealed(a.replace('verify','scratch'))}
  jobs=[];fb=[]
  for i in ok:
   r=frame[i];t=prev[i]['text']
   usable=prev[i]['finish']=='stop' and not blocked(t)
   if not usable:fb.append(i)
   for k in ('H','S') if a=='verify' and 'S' in r else ('H',):
    for way in ('D','P') if usable else ('D',):
     for l,rr in (('B',k),(k,'B')):
      jobs.append(dict(id=i,slot=way+l+rr,q=make(r['q'],r[l],r[rr],t if way=='P' else ''),seed=None))
  for i,v in example().items():
   for way in ('BH','HB'):jobs.append(dict(id=i,slot='D'+way,q=make(v['q'],v[way[0]],v[way[1]]),seed=None))
  write(R/'checks'/(a+'-fallback.json'),fb)
  stamp(a,jobs)
  print('active',len(ok),'fallback',len(fb))
if __name__=='__main__':
 {'start':start,'pack':review_scratch,'check':checkjobs}[sys.argv[1]]()

