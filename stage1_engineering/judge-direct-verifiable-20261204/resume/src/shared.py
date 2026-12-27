"""Locations and content-addressed evidence for the single accepted continuation."""
import hashlib,json,os,sys,time,uuid as uuidlib
from pathlib import Path
from datetime import datetime,timezone

SRC=Path(__file__).resolve().parent
BUNDLE=SRC.parent
R=BUNDLE.parent
ENG=R.parent
ROOT=ENG.parent
F=BUNDLE/'run'
OLD=R/'formal'
J=ENG/'judge-joint-cal-20261203/formal/inputs'
CAL=ENG/'judge-qwen-cal-20261130'
SELF=ENG/'judge-qwen-self-20261130'
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
CAL_AD=CAL/'formal/checkpoints/1277'
ENV=ENG/'judge-stage1-20261119/rebuild/env'
PY=ENV/'bin/python'
PIN='e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2'
ACCEPT=ROOT/'analysis/judge-direct-verifiable-20261204/ACCEPTANCE.md'
EOS=(151645,151643)
GENERATIONS={'raw-held':('held',768,8),'cal-held':('held',768,8),'prefix':('train',1536,8),'dialogue':('dialogue',24,0),'terminal-held':('held',768,8),'regression':('public',582,4),'pool':('pool',112,7)}
ORDER=('raw-held','cal-held','prefix','dialogue','anchors','smoke','restore','fit','terminal-held','regression','pool')

def utc():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(Path(p).read_bytes())
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        while chunk:=f.read(8<<20):h.update(chunk)
    return h.hexdigest()
def write(p,x):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name('.'+p.name+'.'+uuidlib.uuid4().hex)
    with tmp.open('x') as f:
        json.dump(x,f,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def seal(p,x):
    if p.exists():
        if read(p)!=x:raise ValueError('immutable record mismatch: '+str(p))
    else:write(p,x)
def event(p,**x):
    with p.open('a') as f:
        f.write(json.dumps(dict(time=utc(),**x),ensure_ascii=False,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
def protocol():
    assert sha(R/'protocol-draft.json')==PIN
    return read(R/'protocol-draft.json')
def files(d):return {str(p.relative_to(d)):sha(p) for p in sorted(d.rglob('*')) if p.is_file()}
def runtime_hashes():
    return {'run.sh':sha(BUNDLE/'run.sh'),**{'src/'+k:h for k,h in files(SRC).items()}}

def old_intact():
    snapshot=files(OLD)
    assert snapshot==read(BUNDLE/'checks/formal-before.json')
    assert read(OLD/'evidence-index.json')=={k:v for k,v in snapshot.items() if k!='evidence-index.json'}
    assert sha(R/'protocol-draft.json')==PIN and PIN in ACCEPT.read_text()
def stage_input(stage):return F/'packages'/GENERATIONS[stage][0]
def output_dir(stage):return F/'raw'/stage
def model_hash(stage):
    p=protocol()
    if stage=='cal-held':return p['model']['control_cal_adapter']
    if stage in ('terminal-held','regression','pool'):
        c=read(F/'checkpoints/1277/commit.json')
        assert c['step']==1277 and c['binding']['protocol']==PIN
        return c['files']['adapter/adapter_model.safetensors']
    return p['model']['base_manifest_sha256']
def request_list(stage):
    d=stage_input(stage);index=read(d/'index.json');rep=read(d/'repeats.json')
    _,n,m=GENERATIONS[stage]; rows={x['key']:x for x in index}
    assert len(rows)==len(index)==n and len(set(rep))==len(rep)==m and set(rep)<=rows.keys()
    return [(r,False) for r in index]+[(rows[k],True) for k in rep]
def request_id(row,rep):return ('r-' if rep else 'u-')+row['key']
def heartbeat(stage,**detail):
    write(F/'working'/stage/'progress.json',dict(stage=stage,lease=os.environ['RUN_LEASE'],time=utc(),**detail))
def layout_hash(ids,mask):return digest([list(ids),list(mask),list(range(len(ids)))])
def cuda_parent_guard():
    import ctypes,signal
    parent=int(os.environ['LEASE_PID']);lib=ctypes.CDLL(None)
    assert lib.prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent
    assert os.environ['CUDA_VISIBLE_DEVICES'].startswith('GPU-') and sys.flags.optimize==0
def sandbox(stage,extras):
    from isolate import restrict
    # Libraries on this host also use a few read-only external symlink targets.
    paths=['/usr','/bin','/lib','/lib64','/etc','/sys','/dev','/proc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),ENV,BASE,SRC,R/'protocol-draft.json',F/'working'/stage,*extras]
    abi=restrict(paths)
    for p in (R/'private/held-pairs.json',CAL/'formal/verification/public-pairs.json'):
        try:p.open('rb').close()
        except PermissionError:continue
        raise RuntimeError('worker could read held labels')
    return abi
