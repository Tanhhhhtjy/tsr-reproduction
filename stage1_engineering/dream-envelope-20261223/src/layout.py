from pathlib import Path
import sys,zlib,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fan import *
def store(scale,scope,values):
 p=R/'checks'/(scale+'-'+scope+'.z')
 payload=zlib.compress(b''.join(sorted(values)),6)
 if p.exists():assert zlib.decompress(p.read_bytes())==zlib.decompress(payload)
 else:
  with p.open('xb')as w:w.write(payload)
 return sha(p)
data=inputs()
for unit in units:
 st=time.monotonic()
 b,d=compute(vector_group(data,unit),lambda *aa:print(unit,*aa,flush=True))
 out=signature(b)
 for cl in classes:out[cl]['file_sha256']=store(unit,cl,b[cl])
 save('checks/'+unit+'.json',dict(info=d,sets=out,binding=sha(R/'checks/vectors.json'),scoring=sha(R/'src/fan.py')))
 print(unit,'seconds',round(time.monotonic()-st,3), {k:len(t)for k,t in b.items()},flush=True)
 del b,d
record('checks/fans.json',dict(complete=True,outputs={k:sha(R/'checks'/(k+'.json'))for k in units}))

