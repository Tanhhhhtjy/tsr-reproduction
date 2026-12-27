from pathlib import Path
import time,sys,subprocess,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
assert os.environ['CUDA_VISIBLE_DEVICES']==''
pending=set(read(P/'plan.json')['jobs'])
while pending:
    for j in sorted(pending):
        passfile=P/'verified'/(j+'.json')
        if passfile.exists():pending.remove(j);continue
        receipts=[read(f) for f in (P/'logs').glob('*-'+j+'.lease.json')]
        if not any(r.get('end') and r.get('exit')==0 for r in receipts):continue
        subprocess.run([str(PY),'-IB',str(P/'src/verify_scores.py'),j],check=True);pending.remove(j)
    if pending:time.sleep(10)
subprocess.run([str(PY),'-IB',str(P/'src/final_metrics.py')],check=True)
