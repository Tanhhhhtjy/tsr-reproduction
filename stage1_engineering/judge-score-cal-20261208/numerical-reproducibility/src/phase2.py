"""Start the fixed witness only after clean completion and immutable calibration limits."""
from pathlib import Path
import sys,json,time,subprocess,os,hashlib
d=Path(__file__).resolve().parents[1];os.chdir(d)
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for f,h in read('execution-seal.json').items():assert sha(f)==h
while True:
    l=read('resource-ledger.json')
    cal=[v for v in l if v['mode'].startswith('cal-')]
    assert len(cal)==2
    if any(v.get('exit_code') not in (0,None) for v in cal):raise RuntimeError('incomplete calibration workers')
    if all('end' in v for v in cal):break
    time.sleep(4)
assert len(list(Path('raw/cal').glob('*-full.json')))==512
py=str(d.parents[1]/'judge-stage1-20261119/rebuild/env/bin/python')
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
subprocess.run([py,'-B','src/compute.py','cal'],check=True,env=env)
subprocess.run([sys.executable,'-B','src/lease.py',*[f'witness-{i}-4' for i in range(4)]],check=True)
subprocess.run([py,'-B','src/compute.py','witness'],check=True,env=env)
