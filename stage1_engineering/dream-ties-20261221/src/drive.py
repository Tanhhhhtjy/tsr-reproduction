"""Serial lease; unavailable monitor pauses worker until a reliable snapshot returns."""
import os,sys,csv,fcntl,subprocess,signal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import *
os.umask(0o077)
def event(label,**kw):
 with (R/'logs/lease.jsonl').open('a') as f:print(json.dumps(dict(action=label,utc=utc(),**kw)),file=f)
def snap():
 for t in [15,25,40]:
  def get(flag):return list(csv.reader(subprocess.check_output(['nvidia-smi',flag,'--format=csv,noheader,nounits'],text=True,timeout=t,stderr=subprocess.PIPE).splitlines(),skipinitialspace=True))
  try:
   proc=get('--query-compute-apps=gpu_uuid,pid')
   if any(len(z)!=2 or not z[0].startswith('GPU-') or not z[1].isdigit() for z in proc):raise ValueError('process list')
   dev=get('--query-gpu=index,uuid,name,memory.used,utilization.gpu')
   if not dev or any(len(z)!=5 or not z[1].startswith('GPU-') for z in dev):raise ValueError('inventory')
   return {u:(r,{int(y) for x,y in proc if x==u}) for r in dev for u in [r[1]] if r[3].isdigit() and r[4].isdigit()}
  except (subprocess.SubprocessError,OSError,ValueError,csv.Error) as e:event('RETRY',timeout=t,why=type(e).__name__);time.sleep(2)
 return {}
def idle(v):return v and 'A800' in v[0][2] and int(v[0][3])<=16 and int(v[0][4])==0 and not v[1]
def env(uid,tag):
 env=os.environ.copy()
 for k in list(env):
  if any(x in k.upper() for x in ['TOKEN','SECRET','KEY','PROXY','CREDENTIAL']):env.pop(k,None)
 temp=R/'work'
 for key in ['XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','TMPDIR','HF_HOME','TRITON_HOME','CUDA_CACHE_PATH','HF_DATASETS_CACHE','TORCH_HOME','TORCH_EXTENSIONS_DIR','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR','VLLM_CACHE_ROOT','VLLM_CONFIG_ROOT','RAY_TMPDIR']:
  path=temp/key.lower();path.mkdir(exist_ok=True)
  env[key]=str(path)
 env.update(CUBLAS_WORKSPACE_CONFIG=':4096:8',CUDA_DEVICE_ORDER='PCI_BUS_ID',CUDA_VISIBLE_DEVICES=uid,LEASE_PID=str(os.getpid()),RUN_LEASE=tag,HF_HUB_OFFLINE='1',HF_DATASETS_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1',VLLM_NO_USAGE_STATS='1',RAY_USAGE_STATS_ENABLED='0',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2',CUDA_HOME='/usr/local/cuda-12.4',PATH=str(PY.parent)+':'+os.environ['PATH'])
 return env
def book():
 b=sorted((R/'run').glob('*-lease.json'));rows=[read(p) for p in b];seconds=sum(x['seconds'] for x in rows)
 write(R/'resource-ledger.json',dict(seconds=seconds,hours=seconds/3600,leases=rows,updated=utc(),api=0,training=0),False);return seconds
def run(a):
 assert not receipt(a).exists()
 while True:
  for u,v in snap().items():
   if not idle(v):continue
   if idle(now:=snap().get(u)):
    event('DOUBLE_IDLE',first=v[0],second=now[0]);return leased(a,u,now[0])
  progress('WAIT_IDLE',arm=a,gpu_seconds=book(),check_seconds=90);time.sleep(90)
def leased(a,u,s):
 tag=str(time.time_ns())+'-'+a;f=R/'run'/(tag+'-lease.json');line=[str(PY),'-IBu',str(R/'src/worker.py'),a]
 log=(R/'logs'/(tag+'.log')).open('x');t=time.monotonic()
 p=subprocess.Popen(line,env=env(u,tag),stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
 info=dict(before=s,foreign_before=[],uuid=u,command=line,pid=p.pid,start=utc(),arm=a,lease=tag,seconds=0,worker_sha=hfile(R/'src/worker.py'),driver_sha=hfile(Path(__file__)))
 write(f,info);paused=False;why='TECHNICAL_STOP';tick=-1
 def signal_group(sig):
  if p.poll() is None:
   try:os.killpg(p.pid,sig)
   except ProcessLookupError:pass
 try:
  while p.poll() is None:
   x=snap().get(u)
   if p.poll() is not None:break
   if not x:
    if not paused:signal_group(signal.SIGSTOP);paused=True;event('PAUSED',uuid=u,lease=tag)
   else:
    foreign=set()
    for pid in x[1]:
     try:
      if pid!=p.pid and os.getpgid(pid)!=p.pid:foreign.add(pid)
     except ProcessLookupError:foreign.add(pid)
    if foreign:
     info.update(foreign=sorted(foreign));event('FOREIGN',uuid=u,lease=tag,pids=sorted(foreign))
     why='RELEASE_CONFLICT';raise RuntimeError(why)
    if paused:signal_group(signal.SIGCONT);paused=False;event('RESUMED',uuid=u,lease=tag)
   elapsed=time.monotonic()-t
   if int(elapsed/9)>tick:
    tick=int(elapsed/9);info['seconds']=elapsed;write(f,info,False)
    v=read(R/'run/counter.json') if (R/'run/counter.json').exists() else dict(phase='load',n=0,total=850);progress('GPU_PAUSED' if paused else 'INFERENCE',arm=v['phase'],uuid=u,lease=tag,gpu_seconds=book(),eta_stage_seconds=max(10,240-elapsed) if v['phase']!='development' else max(4,v['elapsed']*(v['total']-v['n'])/max(1,v['n'])),n=v['n'],total=v['total'],completed=[])
   time.sleep(3)
  if p.returncode!=0:raise RuntimeError('worker '+a+' exit '+str(p.returncode))
  res=read(receipt(a));assert res['arm']==a and res['lease']==tag and res['n']==len(res['rows'])
  info['sha256']=hfile(receipt(a));why='SEALED'
 finally:
  if p.poll() is None:
   signal_group(signal.SIGKILL if paused else signal.SIGTERM)
   try:p.wait(timeout=6)
   except subprocess.TimeoutExpired:signal_group(signal.SIGKILL);p.wait()
  info.update(end=utc(),seconds=time.monotonic()-t,status=why,rc=p.returncode)
  write(f,info,False);log.close();sec=book()
  progress(why,arm=a,gpu_seconds=sec,lease=tag,uuid=u,rc=p.returncode,completed=local('run/counter.json')['n'] if (R/'run/counter.json').exists() else 0)

def start():
 lock=(R/'run/controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
 doc=protocol();assert local('checks/preflight.json')['passed']
 assert not receipt('read').exists() and not os.environ.get('CUDA_VISIBLE_DEVICES')
 print('frozen',hfile(R/'protocol.json'),utc(),flush=True)
 while True:
  try:
   run('read');break
  except RuntimeError as exc:
   if str(exc)!='RELEASE_CONFLICT':raise
   if receipt('read').exists():break
   time.sleep(20)
 print('complete',utc(),local('raw/read.json')['n'],flush=True)
if __name__=='__main__':start()

