"""Launch as a new session with no PTY or inherited pipes."""
import os,subprocess,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
run=root/'formal'
os.umask(0o077)
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
cmd=[str(root.parent/'judge-stage1-20261119/rebuild/env/bin/python'),'-B',str(root/'runtime/driver.py')]
with (run/'logs'/f'{time.time_ns()}-driver.log').open('x') as stream:
    p=subprocess.Popen(cmd,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
print(p.pid)
