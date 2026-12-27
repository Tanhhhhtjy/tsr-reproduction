"""Monitor the diagnostic's own workers only; source run remains read-only."""
from pathlib import Path
from datetime import datetime,timezone
import csv,os,signal,subprocess,sys,time,json
D=Path(__file__).resolve().parents[1]
def utc():return datetime.now(timezone.utc).isoformat()
def query(arg):
    out=subprocess.check_output(['nvidia-smi',arg,'--format=csv,noheader,nounits'],text=True,timeout=20)
    return list(csv.reader(out.splitlines(),skipinitialspace=True))
def snap():
    inv={u:(name,int(used),int(util)) for u,name,used,util in query('--query-gpu=uuid,name,memory.used,utilization.gpu')}
    apps={u:set() for u in inv}
    for u,p in query('--query-compute-apps=gpu_uuid,pid'):apps[u].add(int(p))
    return inv,apps
def idle(inv,apps,u):return 'A800' in inv[u][0] and inv[u][1]<=16 and inv[u][2]==0 and not apps[u]
jobs=[];book=[]
def save():
    tmp=D/'resource-ledger.tmp';tmp.write_text(json.dumps(book,indent=1)+'\n');tmp.replace(D/'resource-ledger.json')
def launch(mode,us):
    inv,apps=snap()
    if not all(idle(inv,apps,u) for u in us):raise RuntimeError('lease admission lost')
    cur=D/'scratch'/mode;cur.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=','.join(us),CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',LEASE_PID=str(os.getpid()),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    for name in ['HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TMPDIR','TORCHINDUCTOR_CACHE_DIR']:env[name]=str(cur)
    py=D.parents[1]/'judge-stage1-20261119/rebuild/env/bin/python'
    cmd=[str(py),'-B',str(D/'src/worker.py'),mode]
    tag=str(time.time_ns());log=D/'logs'/(mode+'-'+tag+'.log')
    with log.open('x') as fd:p=subprocess.Popen(cmd,stdout=fd,stderr=subprocess.STDOUT,env=env,stdin=subprocess.DEVNULL)
    rec=dict(command=cmd,mode=mode,begin=utc(),uuids=us,pid=p.pid,idle_evidence={u:inv[u] for u in us},log=str(log),events=[])
    jobs.append((p,time.monotonic(),rec));book.append(rec);save()
ledger=D/'resource-ledger.json'
if ledger.exists():book.extend(json.loads(ledger.read_bytes()))
try:
    for mode in sys.argv[1:] or ['bf16','fp32']:
        inv,apps=snap()
        uu=[u for u in inv if idle(inv,apps,u) and all(u not in j[2]['uuids'] for j in jobs)]
        needed=2 if mode=='fp32' else 1
        if len(uu)<needed:raise RuntimeError('not enough idle full UUIDs')
        launch(mode,uu[:needed])
    while any(p.poll() is None for p,_,_ in jobs):
        try:inv,apps=snap()
        except (OSError,ValueError,subprocess.SubprocessError):inv={};apps={}
        for p,start,r in jobs:
            if 'end' in r:continue
            if p.poll() is not None:
                r.update(end=utc(),exit_code=p.returncode,card_seconds=(time.monotonic()-start)*len(r['uuids']));save();continue
            if any(u not in apps for u in r['uuids']):
                if not r.get('paused'):
                    p.send_signal(signal.SIGSTOP);r['paused']=True;r['events'].append([utc(),'pause_unknown_status'])
            elif any(apps[u]-{p.pid} for u in r['uuids']):
                p.kill();r['events'].append([utc(),'released_foreign_process'])
            elif r.pop('paused',False):
                p.send_signal(signal.SIGCONT);r['events'].append([utc(),'resume_monitor_verified'])
        save();time.sleep(3)
finally:
    for p,start,r in jobs:
        if p.poll() is None:p.kill();p.wait()
        if 'end' not in r:r.update(end=utc(),exit_code=p.returncode,card_seconds=(time.monotonic()-start)*len(r['uuids']))
    save()
if any(p.returncode for p,_,_ in jobs):sys.exit(1)
