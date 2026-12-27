import hashlib,json,os,sys,time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
ENG=OUT.parent
ROOT=ENG.parent
WORK=ENG/'judge-continuous-20261123'
B=ENG/'judge-b1-20261123'
REBUILD=ENG/'judge-stage1-20261119/rebuild'
FORM=B/'formal'
COT=WORK/'cot'
DEC=ROOT/'analysis/judge-strategy-20261126/INDEPENDENT_VALIDATION_DECISION.md'
L=WORK/'formal/runs/L/checkpoint-1277'
PL=WORK/'phase3/runs/PL/adapter'
PYTHON=REBUILD/'env/bin/python'
CPU=Path('/mnt/ultrarag_env/bin/python')
sys.path.extend(map(str,[FORM/'src',B/'src',WORK/'src']))
def read(p):
    return json.loads(Path(p).read_bytes())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<22),b''):h.update(chunk)
    return h.hexdigest()
def key(s):return hashlib.sha256(s.encode()).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def write(p,x):
    p=Path(p).resolve();assert OUT in p.parents
    p.parent.mkdir(exist_ok=True,parents=True);t=p.with_name(p.name+'.tmp.'+str(os.getpid()))
    t.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    os.replace(t,p)
def freeze(p,x):
    if p.exists():assert read(p)==x,p
    else:write(p,x)
def pin(p,h):
    assert sha(p)==h,p
def progress(action,**fields):
    write(OUT/'progress.json',dict(action=action,arm='independent PL',gpu_uuid=os.environ.get('CUDA_VISIBLE_DEVICES') or None,
          updated_unix=time.time(),api_calls=0,new_formal_fits=0,**fields))
def isolate():
    def audit(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):raise PermissionError('offline evaluation')
        if event=='open' and isinstance(args[0],(bytes,str,os.PathLike)):
            name=os.fsdecode(args[0])
            if 'judge_openai.env' in name or '/receipts/' in name:raise PermissionError('sealed external labels')
            if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_CREAT|os.O_APPEND) and not name.startswith('/dev/'):
                if OUT not in Path(name).resolve().parents:raise PermissionError(name)
    sys.addaudithook(audit)
def environment(gpu=None):
    env={k:v for k,v in os.environ.items() if not any(t in k.upper() for t in ('PROXY','WANDB','API_KEY','SECRET','OPENAI','HF_TOKEN','ACCESS_TOKEN'))}
    for k in ('HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TORCH_HOME','TMPDIR','TRITON_CACHE_DIR','NUMBA_CACHE_DIR','MPLCONFIGDIR','TORCH_EXTENSIONS_DIR','TORCHINDUCTOR_CACHE_DIR'):
        d=OUT/'cache'/k;d.mkdir(exist_ok=True,parents=True);env[k]=str(d)
    env.update(CUDA_VISIBLE_DEVICES=gpu or '',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
       HF_HUB_DISABLE_TELEMETRY='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
    return env
def launch_cpu(script,*args,interpreter=PYTHON):
    import subprocess
    with (OUT/'logs'/(script+'.log')).open('a') as f:
        subprocess.run([str(interpreter),'-IBu',str(SRC/script),*args],stdout=f,stderr=f,env=environment(),cwd=OUT,check=True)
