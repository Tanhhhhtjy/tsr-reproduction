"""Byte/dtype and independently recomputed spot checks of the deployment artifacts."""
import sys,math,struct,concurrent.futures,contextlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import numpy as np
geo=read(R/'checks/geometry.json');assert geo['passed']
def check(p):
 path,want=p; got=hfile(path);assert got==want,path
 return (str(path.relative_to(P)),[got,path.stat().st_size,path.stat().st_mtime_ns])
jobs=[];shots=[]
for arm,path in models.items():
 b=read((M/('M1' if arm=='judge' else 'Mf1'))/'.done.json')['files']
 for fn in ('config.json','special_tokens_map.json','generation_config.json','tokenizer.json','tokenizer_config.json','model.safetensors.index.json'):
  jobs.append((path/fn,b[fn]))
 for part in geo['parts']:
  filename=part['file']
  if arm in A[1:] or arm=='judge':jobs.append((path/filename,part['sha256'][arm] if arm in A[1:] else b[filename]))
  else:
   assert b[filename]==part['sha256']['Mf1']
   p=path/filename;shots.append((str(p.relative_to(P)),[b[filename],p.stat().st_size,p.stat().st_mtime_ns]))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:out=dict(shots+list(ex.map(check,jobs)))
assert len(out)==40
def readhead(p,ctx):
 f=ctx.enter_context(p.open('rb'));l=int.from_bytes(f.read(8),'little');d=json.loads(f.read(l));d.pop('__metadata__',None);return f,l+8,d
def roundword(z):
 a=z.view('uint32');hi=a>>16;lo=a&65535
 return (hi+((lo>32768)|((lo==32768)&((hi&1)>0)))).astype('<u2')
observed=0;nt=0
for part in geo['parts']:
 with contextlib.ExitStack() as ctx:
  inputs=[readhead(p/part['file'],ctx) for p in (M/'M0',M/'M1',M/'Mf1',models['forward'],models['reverse'])]
  assert all(x[2]==inputs[0][2] for x in inputs)
  for name,coords in inputs[0][2].items():
   start,end=coords['data_offsets'];n=(end-start)//2
   width=min(n,16384);pos=int(digest('byte|'+name),16)%(n-width+1)
   cols=[]
   for f,h,hd in inputs:
    f.seek(h+start+2*pos);raw=f.read(width*2);assert len(raw)==width*2
    cols.append(np.frombuffer(raw,'<u2'))
   a,b,c=[(x.astype('uint32')<<16).view('<f4') for x in cols[:3]];step=(b-a)*np.float32(.3)
   assert np.array_equal(roundword(c+step),cols[3]) and np.array_equal(roundword(c-step),cols[4])
   nt+=1;observed+=width
assert nt==291
write(R/'checks/assets.json',dict(files=out,spotcheck_parameters=observed,tensors=nt,opposite_signs=True,meta='Mf1 hash verified during construction. Both derived models and M1 judge rehashed separately.'))
print('ASSETS_PASS',nt,observed)

