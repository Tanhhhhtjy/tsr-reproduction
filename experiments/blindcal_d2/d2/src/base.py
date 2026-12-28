"""CPU or worker utilities. All project inputs are training-only or asset provenance."""
from pathlib import Path
import sys,os,json,time,hashlib,datetime,fcntl,signal,subprocess,ctypes
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
D=Path(os.getenv("BLINDCAL_D2_HOME",str(HERE.parent))).resolve()
E=D.parents[1]; ROOT=E.parent
PY=E/'judge-stage1-20261119/rebuild/env/bin/python'
MODEL=E/'judge-visibility-probe-20261129/assets/qwen'
VER=E/'judge-verify-cal-20261207'
SC=E/'judge-score-cal-20261208/safety-revision-2'
PC=E/'judge-paircal-20261212'
SPEC=ROOT/'writing/superaris/judge-blindcal-20261228/D2_DECOUPLED_AND_FIT_SPEC.md'
PRIV=D/'private'
UIDS=['GPU-c8f9545e-87cc-19cd-973c-eb0515e149e0','GPU-9405cd2a-03ad-c4ce-8ec3-8d481cdf9961']
D0=D.parent/'d0'
FIT=D.parent/'fit'
D1=D.parent/'d1'
PL=ROOT.parent/'plasticity/engineering/mfl-runs'
WP=PL/'post/wave_queue_0_1'
C='extract';V='postc'
Q='blind';B='pair';T='postq';U='postb'
SEED='BlindCheck-Cal/D2/training-only/20261228/v3'
PROXY=('studio','courier','gallery')
OLD=('crates','balance','column','both','priority','schema','band','unless_mutex','consensus')
STYLES=('short','dual_front','dual_back','natural_cot')
END=(151643,151645)
def ensure(ok,msg='integrity check'):
    if not ok:raise ValueError(msg)
def iso(t):return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
def utc():return iso(time.time())
def local():return datetime.datetime.now().astimezone().isoformat()
def read(p):return json.loads(Path(p).read_bytes())
def compact(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def sha(b):return hashlib.sha256(b).hexdigest()
def th(s):return sha(s.encode())
def idh(x):return th(compact(x))
def order(*args):return idh([SEED,*args])
def hashfile(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        while b:=f.read(4194304):h.update(b)
    return h.hexdigest()
def put(p,b,fixed=False):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    if type(b)==str:b=b.encode()
    if fixed and p.exists():
        ensure(p.read_bytes()==b,'immutable '+str(p));return
    q=p.with_name(p.name+'.'+str(os.getpid())+'.tmp')
    with q.open('wb')as fp:fp.write(b);fp.flush();os.fsync(fp.fileno())
    os.replace(q,p)
def save(p,d,fixed=False):put(p,json.dumps(d,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n',fixed)
def write(p,d):save(p,d,True)
def logline(p,o):
    with Path(p).open('a')as f:f.write(compact(o)+'\n');f.flush();os.fsync(f.fileno())
def emit(evt,**kw):logline(D/'logs/events.jsonl',dict(event=evt,utc=utc(),**kw))
def status(state,**kw):save(D/'progress.json',dict(status=state,clock=local(),formal_steps=0,external_api=0,**kw))
def digest_code():
    return {p.name:hashfile(p)for p in sorted(HERE.iterdir()) if p.is_file() and p.suffix in ('.py','.json','.sh')}
def pin():return hashfile(D/'protocol.json')
def verify_pin():
    p=read(D/'protocol.json')
    ensure(read(D/'freeze.json')['protocol']==pin() and p['runtime']==digest_code(),'protocol/runtime binding')
    for k,h in p['inputs'].items():ensure(hashfile(D/k)==h,k)
    return p

STAGES=(Q,C,B,T,V,U)
NREQ={Q:256,C:None,B:512,T:16,V:None,U:80}
def count(st):
    if NREQ[st] is not None:return NREQ[st]
    m=stage_dir(st)/'manifest.json'
    return sum(v['n'] for v in read(m)['batches'].values())if m.exists()else (96 if st==C else 24)
def total_calls():return sum(count(st) for st in STAGES)
def input_pin():
    return idh([SEED,hashfile(HERE/'prompts.json'),NREQ])
def job_id(v,arm,i):
    return order('anonymous-call',v,arm,i)
def make_seed(v,k):
    return int(order('rng',v,k)[:15],16)
def stage_dir(st):
    ensure(st in STAGES)
    return D/'inputs'/st
def eosfree(t):
    return t[:-1] if t and t[-1]in END else t
def clear_devices():
    ensure(os.environ.get('CUDA_VISIBLE_DEVICES')=='','A CPU command has a visible GPU')
