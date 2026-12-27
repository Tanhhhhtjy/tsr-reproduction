"""Verify all PR1 input files, retaining the check as independent evidence."""
import json,hashlib,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
assert sys.flags.isolated
b=Path(__file__).resolve().parents[1]
def read(f):return json.loads(f.read_bytes())
manifest=read(b/'base-verification.json')['files']
arch=next((b.parents[2]/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('*1113a'))
official=read(arch/'provenance/base-model-manifest.json')['files']
if {x['file']:x['sha256'] for x in official}!={x['file']:x['sha256'] for x in manifest}:raise RuntimeError('incorrect manifest')
data=read(b/'data-verification.json')['files']; off_data=read(arch/'provenance/dataset-manifest.json')
if {x['path']:x['sha256'] for x in off_data}!={x['file']:x['sha256'] for x in data}:raise RuntimeError('incorrect dataset manifest')
def one(row):
 path,h=row
 a=hashlib.sha256()
 with path.open('rb') as f:
  for c in iter(lambda:f.read(8<<20),b''):a.update(c)
 if a.hexdigest()!=h:raise RuntimeError('input digest mismatch '+str(path))
 s=path.stat()
 return dict(file=str(path.relative_to(b)),sha256=h,size=s.st_size,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns,inode=s.st_ino)
jobs=[(b/k/x['file'],x['sha256']) for k,l in [('base',manifest),('data',data)] for x in l]
with ThreadPoolExecutor(4) as ex:cert=list(ex.map(one,jobs))
(b/'input-check.json').write_text(json.dumps(dict(time=datetime.now().astimezone().isoformat(),files=cert),indent=2)+'\n')
print('verified',len(cert))
