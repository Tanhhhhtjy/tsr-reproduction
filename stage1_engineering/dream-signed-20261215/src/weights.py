"""CPU-only. Never load executable checkpoint objects; copy layout, patch BF16 tensor bytes."""
import os,sys,time,math,hashlib,struct,json,contextlib,shutil,datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import torch
assert os.environ.get("CUDA_VISIBLE_DEVICES")=="" and sys.byteorder=='little'
R=Path(__file__).resolve().parents[1];B=R.parent/'judge-stage1-20261119/rebuild'; M=B/'run/models'
def h(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,d):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n');t.replace(p)
arms=['M0','M1','Mf1'];signed=['forward','reverse']
orig=read(R.parent/'dream-feasibility-20261215/geometry.json')
pins={a:read(M/a/'.done.json')['files'] for a in arms}
torch.set_num_threads(2);torch.set_num_interop_threads(1)
def make(i):
 name=f'model-{i:05}-of-00004.safetensors'
 with torch.inference_mode(),contextlib.ExitStack() as handles:
  def handle(p,m):return handles.enter_context(p.open(m))
  ins=[handle(M/a/name,'rb') for a in arms]
  cuts=[handle(R/'weights'/a/(name+'.part'),'wb') for a in signed]
  hashes=[hashlib.sha256() for _ in range(5)]
  def put(k,b):hashes[k].update(b)
  def head(f):
   b=f.read(8);return b+f.read(struct.unpack('<Q',b)[0])
  hd=[head(f) for f in ins];assert hd[0]==hd[1]==hd[2]
  for k in range(5):put(k,hd[0])
  for f in cuts:f.write(hd[0])
  hh=json.loads(hd[0][8:]);hh.pop('__metadata__',None);size=0
  for v in sorted(hh.values(),key=lambda t:t['data_offsets']):
   x,y=v['data_offsets'];assert v['dtype']=='BF16' and x==size and y-x==2*math.prod(v['shape']);size=y
  n=0;acc=[0.,0.,0.,0.,0.];count=[0,0]
  while n<size:
   length=min(2**23,size-n);bufs=[bytearray(length) for _ in ins];w=[]
   for j,(f,b) in enumerate(zip(ins,bufs)):
    assert f.readinto(b)==length;put(j,b);w.append(torch.frombuffer(b,dtype=torch.bfloat16).float())
   old,new,start=w;H=new-old;d=H*0.30;extra=[]
   for j,z in enumerate([start+d,start-d]):
    a=z.bfloat16();blob=memoryview(a.view(torch.int16).numpy()).cast('B')
    cuts[j].write(blob);put(j+3,blob)
    v=(a.float()-start).double();extra.append(v);count[j]+=int(torch.count_nonzero(v))
   l,r=extra
   for j,(u,v) in enumerate([(l,l),(r,r),(l,r),(l,H.double()),(H.double(),H.double())]):acc[j]+=torch.dot(u,v).item()
   n+=length
  for f in cuts:f.flush();os.fsync(f.fileno())
  for k,(f,a) in enumerate(zip(ins,arms)):
   assert not f.read(1) and hashes[k].hexdigest()==pins[a][name]==orig['meta']['shards'][a+'/'+name]
  assert all(math.isfinite(x) for x in acc)
  for a in signed:
   p=R/'weights'/a/name;assert not p.exists();p.with_name(name+'.part').replace(p)
  info=dict(part=i,file=name,sha256={a:d.hexdigest() for a,d in zip(arms+signed,hashes)},counts=count,n=n//2,sums=acc)
  save(R/'checks'/f'part{i}.json',info);print('built',i,n//2,time.time(),flush=True)
  return info
def main():
 start=time.time()
 for a in signed:
  base=R/'weights'/a;base.mkdir(exist_ok=True)
  for fn in ['config.json','generation_config.json','model.safetensors.index.json','special_tokens_map.json','tokenizer.json','tokenizer_config.json']:
   src=M/'Mf1'/fn;b=src.read_bytes();assert h(b)==pins['Mf1'][fn]
   if not (base/fn).exists():(base/fn).write_bytes(b)
   assert h((base/fn).read_bytes())==h(b)
 def part(i):
  p=R/'checks'/f'part{i}.json';return read(p) if p.exists() else make(i)
 with ThreadPoolExecutor(max_workers=4) as pool:
  parts=list(pool.map(part,range(1,5)))
 n=sum(x['n'] for x in parts);assert n==orig['total']['n']
 a,b,c,d,e=[math.fsum(x['sums'][j] for x in parts) for j in range(5)]
 ratio=math.sqrt(b/a);cos=c/math.sqrt(a*b);changed=[sum(x['counts'][i] for x in parts) for i in [0,1]]
 ref=orig['total']['bf16']['hist03'];same=changed[0]==ref['changes'] and math.isclose(d/e,ref['projection_ratio'],abs_tol=1e-12) and math.isclose(math.sqrt(a/e),ref['norm_ratio'],abs_tol=1e-12)
 ok=same and .95<=ratio<=1.05 and cos<=-.95
 out=dict(start=start,end=time.time(),n=n,changed=changed,ratio=ratio,cos=cos,match_previous=same,passed=ok,source=h(Path(__file__).read_bytes()),parts=parts)
 save(R/'checks/geometry.json',out);print({k:v for k,v in out.items() if k!='parts'})
 assert ok
if __name__=='__main__':main()

