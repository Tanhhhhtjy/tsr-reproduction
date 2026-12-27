"""Independent third block for the physical plausibility of a signed control, no model construction."""
import hashlib,contextlib,json,struct
import numpy as np
from pathlib import Path
R=Path(__file__).resolve().parents[1];D=R.parent/'judge-stage1-20261119/rebuild/run/models'
def hashed(t):return int(hashlib.sha256(t.encode()).hexdigest(),16)
def rnd(a):
 b=a.view('<u4')
 return (((b>>16)+(((b&65535)>32768)|(((b&65535)==32768)&((b&65536)>0))).astype('<u4'))<<16).view('<f4')
def sample():
 terms=np.zeros(5,dtype='d');records=[]
 with contextlib.ExitStack() as stack:
  files={}
  for a in ['M0','M1','Mf1']:
   for p in sorted((D/a).glob('model-*-of-*.safetensors')):
    f=stack.enter_context(p.open('rb'))
    size=struct.unpack('<Q',f.read(8))[0]
    for name,x in json.loads(f.read(size)).items():
     if name.startswith('model.layers.') and len(x['shape'])==2:
      files[(a,name)]=(f,size+8+x['data_offsets'][0])
  for v in json.loads((R/'checks/master.json').read_bytes())['coordinates']:
   k=v['key'];n=v['n'];skip=[v['block'],(v['block']+1+hashed('offset|'+k)%1023)%1024]
   j=hashed('third|'+k)%1024
   while j in skip:j=(j+1)%1024
   xs=[]
   for a in ['M0','M1','Mf1']:
    f,ofs=files[a,k];f.seek(ofs+j*n*2)
    x=(np.frombuffer(f.read(n*2),'<u2').astype('<u4')<<16).view('<f4')
    assert x.size==n;xs.append(x)
   old,now,z=xs;w=np.float32(0.3)*(now-old)
   u=(rnd(z+w)-z).astype('d');v=(rnd(z-w)-z).astype('d')
   terms+=np.array([u@u,v@v,u@v,np.count_nonzero(u+v),n])
   records.append((k,j))
 ss,tt,dot,asym,n=terms
 return dict(n=int(n),asymmetric=int(asym),norm_minus_div_plus=np.sqrt(tt/ss),cosine=dot/np.sqrt(ss*tt),sum_squares_and_product=[ss,tt,dot],hash_slots=hashlib.sha256(json.dumps(records).encode()).hexdigest(),scope='exploratory third non-overlapping block from same 224 matrices; does not replace a full check')
out=sample();print(out)
p=R/'checks/opposite.json'
if p.exists():assert json.loads(p.read_bytes())==out
else:p.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')

