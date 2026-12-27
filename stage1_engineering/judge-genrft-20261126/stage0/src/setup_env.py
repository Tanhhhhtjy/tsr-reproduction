import os,sys,time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
ENG=OUT.parents[1]
ROOT=ENG.parent
PRE=ENG/'judge-srkl-20261126/preflight'
B1=ENG/'judge-b1-20261123'
HIST=ENG/'judge-continuous-20261123/cot'
DEC=ROOT/'analysis/judge-strategy-20261126/GEN_RFT_STAGE0.md'
sys.path.insert(0,str(PRE/'src'))
import workspace as ws
from workspace import load,sha,pin,key,seal,dump,env,PY
ws.OUT=OUT
SEED=20261123
def progress(stage,completed,total,**other):
    dump(OUT/'progress.json',dict(stage=stage,completed=completed,planned=total,updated_unix=time.time(),
        gpu_uuid=os.environ.get('CUDA_VISIBLE_DEVICES') or None,new_fits=0,api_calls=0,**other))
def guard(blind=False):
    ws.isolate()
    if blind:
        def forbid(event,args):
            if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
                s=os.fsdecode(args[0])
                if any(k in s for k in ('/withheld/','preference.jsonl','/inputs/pairs.json','/cot/sample.json','/schedule.json','/checks/A.json','/checks/B.json','adapter_model.safetensors')):
                    raise PermissionError('blind B0 worker tried to open excluded file')
        sys.addaudithook(forbid)
