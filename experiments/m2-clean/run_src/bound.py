import sys,os,time,json,hashlib,math,collections,itertools,re
from pathlib import Path
CODE=Path(__file__).resolve().parent
sys.path.insert(0,str(CODE.parent/'src'))
from pins import *
PROT='c3a51ea8c6b1d18a0cd315ff477014e1289b50449b322a23b7ee781266e21f76'
LOCK='b30e9335d63d98745e6bd7a96b43e6f0d32cb447bdd67cf1467b127c950b8327'
BRIDGE=P.parent/'plasticity/engineering/mfl-runs/post/tsr_m2clean_20261231/ready.json'
JUDGES=['J-Raw','J-PairCal']
STAGES=['fit','student']+JUDGES
local=now
def protocol():
 assert file(D/'protocol.json')==PROT and file(D/'freeze.json')==LOCK
 return read(D/'protocol.json')
def software():
 f=read(R/'binding.json')
 assert f['freeze']==LOCK and f['protocol']==PROT
 for name,key in f['files'].items():assert file(D/name)==key,name
 return file(R/'binding.json')
def source(path):
 assert file(path)==read(D/'freeze.json')['files'][str(path.relative_to(D))],path
 return path
def load_tasks():
 return list(rows(source(F/'eval.jsonl')))
def artifact(path):
 return str(path.relative_to(D))
def precheck():
 cpu();protocol()
 z=read(D/'freeze.json')
 for k,h in z['files'].items():
  if 'composition'not in k:assert file(D/k)==h,k
 for k,h in z['external'].items():assert file(k)==h,k
 for base,typ in [(LM,'M1'),(QW,'judge')]:
  for n,(h,size,mt)in read(K/'assets.json')['sources'][typ].items():
   s=(base/n).stat()
   assert (s.st_size,s.st_mtime_ns)==(size,mt)or file(base/n)==h
 pin(PC)
 return software()
def fp16layout(ids,mask):
 import numpy as np
 h=hashlib.sha256()
 h.update(np.asarray(ids,dtype='<i4').tobytes())
 h.update(bytes(mask))
 return h.hexdigest()
def gen_task(r):
 ids=r['prompt'];mask=[1]*len(ids)
 return dict(key=r['key'],ids=ids,mask=mask,sha=fp16layout(ids,mask),cap=r['cap'],kind='student')
def weights(name):
 return R/'weights'/name
def stop(name):
 return (151643,151645) if name in JUDGES else (128001,)
def record_dir(name,rank):return R/'raw'/name/str(rank)
def seal_path(stage):return R/'seals'/(stage+'.json')
def judgepath(rank):return R/'plans'/f'pack-{rank}.jsonl'
def readplan():return read(R/'plans/index.json')
def model_key(a,rank):
 assert rank in (0,1)and a==5
 return f'C{a}s{42+rank}'
def names(rank):
 return [model_key(5,rank)]
def model_pin(name):
 if name=='M1':return file(K/'assets.json')
 if name=='J-Raw':return file(K/'assets.json')
 if name=='J-PairCal':return PINS[PC]
 return read(weights(name)/'finished.json')['weights']
def check_slot(x,model=None):
 assert x['receipt']==sig({k:v for k,v in x.items()if k!='receipt'})
 if model:assert x['actor']==model
 ids=x['ids'];assert len(ids)>0 and len(ids)<=x['cap'] and x['id_sha']==sig(ids)
 assert all(v not in stop(x['actor'])for v in ids[:-1])
 assert (x['stop']=='CAP'and ids[-1]not in stop(x['actor'])and len(ids)==x['cap'])or(x['stop']=='EOS'and ids[-1]in stop(x['actor']))
def packfiles(actor,rank):
 return sorted(record_dir(actor,rank).glob('*.json'))
def collected(actor,rank,strict=True):
 out={}
 for path in packfiles(actor,rank):
  z=read(path)
  assert z['actor']==actor and z['protocol']==PROT and z['rank']==rank
  for x in z['rows']:
   if strict:check_slot(x,actor)
   assert x['key']not in out
   out[x['key']]=x
 return out
def inputs(actor,rank):
 if actor in JUDGES:
  p=judgepath(rank);m=readplan()['shards'][str(rank)]
  assert file(p)==m['sha256']
  items=list(rows(p));assert len(items)==m['n']
  return items
 assert actor in names(rank)
 return [gen_task(t)for t in load_tasks()]
def tile(item):
 n=sum(item['mask'])+item['cap']
 if item['kind']=='student':
  # KV budget ~15.5 GiB. Keep long-form IFEval in one bucket to avoid repeated tails.
  if item['cap']==2048:return 48,2560
  return 80,1536
 for b,c in [(56,608),(40,864),(32,1088),(24,1472),(20,1760),(16,2208),(12,2944),(8,4416),(6,5888),(4,8192),(2,16384),(1,32768)]:
  if n<=c:return b,c
 raise ValueError('no KV tile for untruncated input')
def seal_stage(stage):
 if stage=='fit':
  paths={};updates={}
  for name in MODELS:
   p=weights(name);doc=read(p/'finished.json')
   assert doc['actor']==name and doc['weights']==file(p/'adapter_model.safetensors')
   assert doc['trace']==file(p/'steps.json') and doc['config']==file(p/'adapter_config.json')
   l=read(p/'steps.json')
   assert len(l)==doc['steps']and abs(l[0]['loss']-math.log(2))<1e-4
   paths[name]=file(p/'finished.json');updates[name]=len(l)
  assert updates=={'C5s42':43,'C5s43':43}
  info={'steps':updates,'finished':paths}
 else:
  actors=MODELS if stage=='student'else [stage]
  slots={};count=nt=0
  for name in actors:
   seen=set();nn=0
   for rank in (0,1):
    if stage=='student' and name not in names(rank):continue
    for f in packfiles(name,rank):
     z=read(f);assert z['protocol']==PROT and z['actor']==name and z['rank']==rank
     for x in z['rows']:
      assert x['key'] not in seen
      seen.add(x['key']);nt+=len(x['ids']);nn+=1
     slots[artifact(f)]=file(f)
   assert nn==(1600 if stage=='student'else readplan()['n'])
   count+=nn
  info={'parts':slots,'n':count,'ntokens':nt}
 dump(seal_path(stage),dict(protocol=PROT,stage=stage,at=now(),**info))
