from pathlib import Path
import concurrent.futures,hashlib,json,urllib.request as u
E=Path(__file__).resolve().parents[1]
REV='990b2711a36180dd19d9c94b8627844866f8982a'
HOST='https://hf-mirror.com'
API=HOST+'/api/datasets/nvidia/HelpSteer2'
def read(url,size=-1):
 op=u.build_opener(u.ProxyHandler({}))
 with op.open(url,timeout=45) as f:return f.read(size)
def fetch(name):
 parent=name.rpartition('/')[0]
 spec=next(v for v in json.loads(read(API+'/tree/'+REV+'/'+parent+'?expand=true')) if v['path']==name)
 for route in ['resolve','raw']:
  url=HOST+'/datasets/nvidia/HelpSteer2/'+route+'/'+REV+'/'+name
  try:
   b=read(url,spec['size']+1)
   assert len(b)==spec['size']
   h=hashlib.sha256(b).hexdigest()
   if 'lfs' in spec:assert h==spec['lfs']['oid']
   else:assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==spec['oid']
   (E/'sources'/Path(name).name).write_bytes(b)
   print(name,len(b),h,flush=True)
   return dict(path=name,revision=REV,sha256=h,bytes=len(b),git_oid=spec['oid'],url=url)
  except Exception as e:print(name,route,repr(e),flush=True)
 raise RuntimeError(name)
files=['README.md','preference/preference.jsonl.gz','train.jsonl.gz','validation.jsonl.gz']
with concurrent.futures.ThreadPoolExecutor(4) as ex:
 pending={f:ex.submit(fetch,f) for f in files}
 result={}
 for f,job in pending.items():
  try:result[f]=job.result()
  except Exception as e:result[f]={'error':repr(e)}
if 'error' in result['README.md']:
 import subprocess,sys
 subprocess.run([sys.executable,'-IB',str(E/'src/card.py')],check=True)
 result['README.md']=json.loads((E/'card-source.json').read_text())
 result['README.md']['bytes']=(E/'sources/README.md').stat().st_size
(E/'sources.json').write_text(json.dumps(result,indent=2)+'\n')
if any('error' in obj for obj in result.values()):raise RuntimeError('incomplete publisher snapshot')
