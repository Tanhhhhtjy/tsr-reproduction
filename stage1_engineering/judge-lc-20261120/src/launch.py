from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

SRC=Path(__file__).resolve().parent
sys.path.insert(0,str(SRC))
from pool import W,OLD,put,read,now
sys.path.insert(0,str(OLD/'rebuild/src'))
from check_gpus import probe
PY=OLD/'rebuild/env/bin/python'
API=Path('/mnt/ultrarag_env/bin/python')


def call(name,args,gpu=''):
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
        TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',
        CUBLAS_WORKSPACE_CONFIG=':4096:8',TMPDIR=str(W/'tmp'))
    for key in ['XDG_CACHE_HOME','HF_HOME','TORCH_HOME','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR','CUDA_CACHE_PATH']:
        env[key]=str(W/'cache'/key.lower())
    start=now();tic=time.monotonic();log=W/'logs'/f'{name}.log'
    with log.open('a') as out:
        print(start,json.dumps(list(map(str,args))),file=out,flush=True)
        proc=subprocess.run(list(map(str,args)),cwd=SRC,env=env,stdout=out,stderr=subprocess.STDOUT)
    receipt=dict(command=list(map(str,args)),start=start,end=now(),seconds=time.monotonic()-tic,exit=proc.returncode,
        host=socket.gethostname(),gpu=gpu)
    put(W/'logs/attempts'/f"{name}-{start.replace(':','_')}.json",receipt)
    (W/'logs'/f'{name}.json').write_text(json.dumps(receipt,indent=2)+'\n')
    if proc.returncode:raise RuntimeError(f'{name} failed ({proc.returncode}), see {log}')


def fleet(stage):
    state=probe();used={ln.split(',')[0] for ln in state['apps'].splitlines()}
    available=[r[1] for r in state['rows'] if r[1] not in used and int(r[3])<=64 and int(r[5])==0 and 'A800' in r[2]]
    put(W/'logs'/f"gpu-{stage}-{time.time_ns()}.json",dict(time=now(),**state,available=available))
    if not available:raise RuntimeError('no idle GPU at launch')
    return available


def forward():
    dev=fleet('dev')
    call('dev',[PY,'-I','-B',SRC/'readout.py','dev',0,1],dev[0])
    cards=fleet('formal')
    with ThreadPoolExecutor(len(cards)) as ex:
        jobs=[ex.submit(call,f'j1-{i}',[PY,'-I','-B',SRC/'readout.py','formal',i,len(cards)],uuid) for i,uuid in enumerate(cards)]
        for job in jobs:job.result()


if __name__=='__main__':
    if sys.argv[1]=='forward':forward()
    else:call(sys.argv[1],[API,'-I','-B',SRC/'evaluate.py',sys.argv[1]])
