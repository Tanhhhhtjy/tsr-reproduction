"""Persist the first measured vLLM call immediately, even while its judge pass is running."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_chain import B,save,eta,now
w=B/'smoke';out=w/'logs/first-generation.json'
while not out.is_file():
    for p in sorted((w/'logs').glob('iter0-current.shard*.log')):
        with p.open('rb') as f:
            f.seek(max(0,p.stat().st_size-(1<<18)))
            for line in f.read().splitlines():
                k=line.find(b'INFERENCE_METRICS ')
                if k<0:continue
                try:call=json.loads(line[k+len(b'INFERENCE_METRICS '):])
                except ValueError:continue
                if call['kind']=='response_generation' and call['requests']>0:
                    save(out,dict(at=now(),log=str(p),calls=[call]))
                    eta(w);print('first generation metrics',now(),flush=True);break
        if out.exists():break
    if not out.exists():time.sleep(3)
while not (w/'PASSED.json').exists():
    if (w/'models/Mf0/trainer_state.json').exists():eta(w)
    time.sleep(10)
eta(w)
