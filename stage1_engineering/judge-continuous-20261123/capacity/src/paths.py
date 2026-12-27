import hashlib, json, os, sys, time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
W=OUT.parent
B=W.parent/'judge-b1-20261123'
OLD=B/'formal'
ROOT=W.parents[1]
FIRST=W/'formal'
DEC=ROOT/'analysis/judge-continuous-20261123/CAPACITY_DECISION.md'
PY=W.parent/'judge-stage1-20261119/rebuild/env/bin/python'
CPU=Path('/mnt/ultrarag_env/bin/python')
sys.path.extend(map(str,[W/'src',OLD/'src',B/'src']))
def load(p):
    return json.loads(Path(p).read_bytes())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''):h.update(block)
    return h.hexdigest()
def restricted(p):
    p=Path(p).resolve()
    if OUT not in p.parents:raise PermissionError(str(p))
    return p
def put(p,r):
    p=restricted(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name(p.name+'.tmp.'+str(os.getpid()))
    with t.open('w') as f:
        json.dump(r,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def pin(p,expected):
    actual=sha(p)
    if actual!=expected:raise ValueError(f'hash mismatch {p}: {actual} != {expected}')
    return actual
PARENTS={'P':W/'phase2/runs/P','L':FIRST/'runs/L'}
ARM='PL-Cap'
REPAIR=W/'repair'
INIT=OUT/'initial-adapter'
TEACHER_CACHE=REPAIR/'teacher-cache'
PH3=W/'phase3'
TEACHER=PH3/'runs/PL/adapter'
def arm_dir(arm):
    if arm not in (ARM,'SMOKE'):raise ValueError(arm)
    return restricted(OUT/'runs'/arm)
def soup_path():
    return arm_dir(ARM)/'checkpoint-1277'
def progress_step(d,step,total,**extra):
    put(d/'cursor.json',dict(step=step,total=total,at=time.time(),**extra))
def isolate(stage):
    def check(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):
            raise PermissionError('network outside offline campaign')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            name=os.fsdecode(args[0])
            if name.endswith('judge_openai.env') or ('/receipts/' in name and stage!='tsr'):
                raise PermissionError('label/credential isolation')
            if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                if not name.startswith('/dev/'):
                    p=Path(name).resolve()
                    if OUT not in p.parents:raise PermissionError(name)
    sys.addaudithook(check)

def verified_state(d):
    current=d/'committed.json'
    if not current.exists():return None
    row=load(current);cp=d/row['path']
    assert cp.resolve().parent==d.resolve() and row['path']==f"checkpoint-{row['step']:04d}"
    for name,value in row['hashes'].items():pin(cp/name,value)
    return row

