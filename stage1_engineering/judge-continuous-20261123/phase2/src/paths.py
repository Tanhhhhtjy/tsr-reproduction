import hashlib, json, os, sys, time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
W=OUT.parent
B=W.parent/'judge-b1-20261123'
OLD=B/'formal'
ROOT=W.parents[1]
FIRST=W/'formal'
DEC=ROOT/'analysis/judge-continuous-20261123/NEXT_DECISION.md'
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
def arm_dir(arm):
    if arm not in ('L2','P','N','R','SMOKE'):raise ValueError(arm)
    return restricted(OUT/'runs'/arm)
def lineage(arm,parent):
    assert arm!='R' or parent=='L2'
    return dict(arm=arm,parent=parent,objective=parent if arm=='R' else ('L2' if arm=='SMOKE' else arm),
                verdict_weight=.6 if arm=='R' else .8,replay_weight=.4 if arm=='R' else 0. if arm=='N' else .2,
                decision=sha(DEC),weights_sha256=sha(OUT/'checks/weights.json'),group1_summary=sha(FIRST/'summary.json'),plan=sha(W/'PLAN.md'),schedule=sha(B/'schedule.json'),
                replay_manifest=sha(OLD/'cache-verification.json'),config=sha(B/'config.json'),
                model_manifest=sha(B/'model-integrity.json'),code={p.name:sha(p) for p in [SRC/'fit.py',SRC/'paths.py',SRC/'recipe.py',OLD/'src/runtime.py',B/'src/preflight.py',B/'src/common.py']})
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

