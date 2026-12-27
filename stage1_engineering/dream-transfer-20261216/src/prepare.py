"""Bind two existing packets without reading comparative or absolute grades."""
from pathlib import Path
import sys, json, collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
sys.path.insert(0,str(F/'src'))
from score_validation import extract_score
sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from lex import lexical
def assets():
 files={}
 for root,expected in [(J,'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26'),(U,'494a3cb8c5270258d7b12a306e951be7a70fab79748d80c34e301858627cca50'),(L,'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28')]:
  p=root/'SHA256SUMS';assert hfile(p)==expected,str(p)
  for s in p.read_text().splitlines():
   sig,name=s.split('  ',1);assert hfile(root/name)==sig,(root,name)
 info=read(M/'M1/.done.json');assert info['global_step']==144
 for k,v in read(L/'checks/assets.json')['files'].items():
  p=P/k
  if p.parent!=M/'M1':continue
  assert hfile(p)==v[0]==info['files'][p.name] and (p.stat().st_size,p.stat().st_mtime_ns)==tuple(v[1:])
  files[k]=v
 assert len(files)==10
 write(R/'checks/assets.json',dict(files=files,global_step=144,verified=True))
def data():
 topics={};inc=read(J/'checks/intake.json');old=read(J/'private/initial.json');safe=read(J/'checks/safe.json')
 assert safe['passed'] and not read(J/'checks/final-veto.json')['topics']
 excluded=set(read(G/'checks/withdrawn.json'))|set(read(O/'checks/withdrawn.json'))
 inputs={};ids=sorted([i for i in safe['allow'] if inc[i]['panel']=='old'],key=int)
 assert len(ids)==57 and not set(ids)&excluded
 for i in ids:
  u=old[i];q=u['q'];a=inc[i]
  assert a['q']==digest(q) and set('BHS')<=set(u) and all(digest(u[k])==a['hashes'][k] and a['scores'][k]==5 for k in 'BSH')
  assert len(set(u[k].strip()for k in 'BSH'))==3
  inputs[i]=(q,{'archive':[(k,u[k]) for k in 'BSH']})
 policy=read(U/'checks/safety.json')
 assert hfile(U/'inputs/judge.json')==policy['jobs_hash']
 judged={x['id']:x for x in read(U/'inputs/judge.json')}
 vals={r['id']:extract_score([r['text']])[0] for r in read(U/'raw/judge.json')['rows']}
 assert len(vals)==len(judged)==557 and set(vals)==set(judged)
 arms=['base','forward','reverse'];qs=read(U/'inputs/questions.json');slots=read(U/'run/slots.json')
 count=collections.Counter()
 refs={}
 for j,v in enumerate(qs):
  z={}
  for a in arms:
   cand=[t for t in slots if t['id']==v['id'] and t['arm']==a]
   assert len(cand)==7 and [s['slot'] for s in cand]==list(range(7))
   ok=[]
   for s in cand:
    ref=s['ref']
    if s['reason'] is not None or ref not in judged:continue
    t=judged[ref];assert digest(v['id']+'\0'+t['answer'].strip())==ref and t['q']==v['q']
    if vals[ref] is not None:ok.append((s,t['answer'],vals[ref]))
   top=max([x[2] for x in ok],default=None)
   assert top in (5,None)
   z[a]=[(s['ref'],ans)for s,ans,p in ok if p==top]
   count[(a,top)]+=1
  key=str(10000+j)
  assert key not in inputs
  inputs[key]=(v['q'],z);refs[key]=v['id']
 assert len(refs)==32
 return inputs,refs
def go():
 assets()
 inp,ref=data();old=read(J/'private/initial.json')
 checked=[(i,named(old[i]['q']))for i in read(L/'inputs/mapping.json')]
 bad=set(read(J/'private/deny.json'))
 early=[named(json.loads(t)['prompt'])for t in (B/'run/data/iter0/D2/train.json').open()]
 sy={json.loads(t)['chosen'][0]['content']for t in (B/'run/data/iter1/D1/train.json').open()};assert len(sy)==1
 system=sy.pop()
 tok=AutoTokenizer.from_pretrained(M/'M1',trust_remote_code=False,local_files_only=True)
 assert tok.eos_token_id==128001
 layouts={};mapping={};screened={};nslot=0;removed={};num=0;coll=collections.Counter()
 for i,(q,arms) in inp.items():
  origin='public' if i in ref else 'old'
  v=named(q);hit=[k for k,z in checked if same(v,z)]
  if hit:removed[i]=dict(near=hit);continue
  checked.append((i,v))
  pre=[dict(role='system',content=system),dict(role='user',content=q)]
  px=tok.apply_chat_template(pre,tokenize=True,add_generation_prompt=False)
  assert px[0]!=128000 and px[-512:][0]!=128000
  x=[128000]+px[-512:]
  signed={};case={};unsafe=digest(q) in bad
  for tag,rows in arms.items():
   case[tag]=[]
   for name,y in rows:
    sig=digest(y)
    g=lexical(q,y)
    screened[i+'/'+sig]=g
    unsafe |= (g['denied'] or g['historical'] or sig in bad or any(k in y or k in q for k in ('<|','|>','<<<','>>>','\0')))
    assert len(y)<=2500 and y.strip()
    if unsafe:continue
    yy=tok.apply_chat_template([dict(role='assistant',content=y)],tokenize=True,add_generation_prompt=False)+[128001]
    assert yy[-3:]==[128001,198,128001] and len(yy)+len(x)<=2048
    signed[sig]=dict(answer=sig,suffix=yy,L=len(y))
    case[tag].append(dict(name=name,answer=sig,L=len(y)))
  if unsafe:removed[i]=dict(safety=True);continue
  if signed:
   cap=max(len(x)+len(t['suffix'])for t in signed.values())
   layouts[i]=dict(prefix=x,candidates=list(signed.values()),cap=cap)
   num+=sum(len(t['suffix'])for t in signed.values())
  nslot+=sum(map(len,case.values()))
  mapping[i]=dict(panel=origin,canonical=ref.get(i,i),question=digest(q),arms=case,early=[k for k,w in enumerate(early)if same(v,w)],trim=len(px)>512)
  coll.update({origin:1,'trim':int(len(px)>512),'seen':bool(mapping[i]['early']),'empty':not signed,'batches':len(case)})
 assert len(mapping)+len(removed)==89
 assert len(mapping)>=81
 for name,payload in [('inputs/mapping',mapping),('inputs/layouts',layouts),('checks/withdrawn',removed),('checks/screen',screened)]:
  write(R/(name+'.json'),payload)
 stats=dict(sets=coll,n=len(layouts),slot=nslot,total_tokens=num,answers=sum(len(z['candidates']) for z in layouts.values()),max_cap=max(z['cap']for z in layouts.values()),removed=len(removed))
 write(R/'checks/stats.json',stats);print(stats)
if __name__=='__main__':go()
