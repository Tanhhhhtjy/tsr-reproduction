"""Validate final receipts and submit the requested owner notification exactly once."""
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def close():
    with (OUT/'report.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        status=load(OUT/'status.json')
        pin(OUT/'summary.json',status['summary_sha256']);s=load(OUT/'summary.json')
        assert s['api_calls']==0 and s['gpu_hours']<=40 and s['new_formal_fits']==1
        assert s['outcome']==status['outcome'] and s['optimizer_steps']==1277
        assert s['cumulative_fits']==['O','L','L2','P','PL-R','PL-Cap']
        if s['outcome']=='PUBLIC_GATE_FAILED':
            assert not all(s['public']['gates'].values()) and s['retention'] is None and not s['sealed'] and not s['tsr_candidate']
        elif not s['sealed']:
            assert s['public']['passed'] and not s['tsr_candidate']
        path=OUT/'report-receipt.json'
        if path.exists():
            r=load(path);assert r['exit_code']==0 and r['outcome']=='completed';return
        args=['superaris','report',str(ROOT),'--id','judge-pl-capacity','--outcome','completed','--message','PL-Cap capacity-arm evidence ready']
        env=dict(os.environ,ARIS_REPO='/home/tjy/.cache/superaris/aris/8f493923f28c3f991dcca1287db97aa780d0969b')
        run=subprocess.run(args,cwd=OUT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if run.returncode:raise RuntimeError(run.stdout)
        receipt=json.loads(run.stdout)
        assert receipt['id']=='judge-pl-capacity' and receipt['outcome']=='completed'
        put(path,dict(**receipt,command=args,exit_code=0,summary=status['summary_sha256']))
if __name__=='__main__':
    if sys.argv[1:]==['--watch']:
        while not (OUT/'status.json').is_file():time.sleep(20)
    close()
