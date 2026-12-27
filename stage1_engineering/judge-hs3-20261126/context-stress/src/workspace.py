import hashlib,json,os,sys,time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
ENG=OUT.parents[1]
ROOT=ENG.parent
B=ENG/'judge-b1-20261123'
OLD=B/'formal'
PREV=ENG/'judge-independent-20261126'
W=ENG/'judge-continuous-20261123'
DATA=B/'sources'
REBUILD=ENG/'judge-stage1-20261119/rebuild'
PY=REBUILD/'env/bin/python'
DEC=ROOT/'analysis/judge-strategy-20261126/HS3_CRITIQUE_KL_DECISION.md'
sys.path.extend(map(str,[B/'src',OLD/'src',W/'src']))
def load(p):return json.loads(Path(p).read_bytes())
def key(text):return hashlib.sha256(text.encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''):h.update(block)
    return h.hexdigest()
def pin(p,v):assert sha(p)==v,str(p)
def dump(p,obj):
    p=Path(p).resolve();assert OUT in p.parents
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+f'.tmp.{os.getpid()}')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n');os.replace(tmp,p)
def seal(p,obj):
    if p.exists():assert load(p)==obj,p
    else:dump(p,obj)
def progress(action,**kwargs):
    dump(OUT/'progress.json',dict(action=action,updated=time.time(),gpu_uuid=os.environ.get('CUDA_VISIBLE_DEVICES') or None,
        formal_steps=0,new_formal_fits=0,api_calls=0,**kwargs))
def isolate():
    def audit(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):raise PermissionError('offline preflight')
        if event=='open' and isinstance(args[0],(bytes,str,os.PathLike)):
            s=os.fsdecode(args[0])
            if any(t in s for t in ('judge_openai.env','/receipts/','judge-independent-20261126/holdout.json','/formal/public/','/retention/','/stage-b/official/')):raise PermissionError('evaluation isolation')
            if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_CREAT|os.O_APPEND) and not s.startswith('/dev/') and OUT not in Path(s).resolve().parents:raise PermissionError(s)
    sys.addaudithook(audit)
def env(gpu=None):
    e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('PROXY','WANDB','API_KEY','SECRET','OPENAI','HF_TOKEN','ACCESS_TOKEN'))}
    for k in ('HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TORCH_HOME','TMPDIR','TRITON_CACHE_DIR','NUMBA_CACHE_DIR','MPLCONFIGDIR','TORCH_EXTENSIONS_DIR','TORCHINDUCTOR_CACHE_DIR'):
        p=OUT/'cache'/k;p.mkdir(exist_ok=True,parents=True);e[k]=str(p)
    e.update(CUDA_VISIBLE_DEVICES=gpu or '',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
        HF_HUB_DISABLE_TELEMETRY='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
    return e
