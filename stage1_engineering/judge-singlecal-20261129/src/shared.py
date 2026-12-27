import json, os, sys, time, hashlib
from pathlib import Path
from fractions import Fraction

OUT=Path(__file__).resolve().parents[1];ENG=OUT.parent;ROOT=ENG.parent
B=ENG/'judge-b1-20261123';OLD=B/'formal';SR=ENG/'judge-srkl-20261126/preflight';V=ENG/'judge-verifier-20261127'
J=ENG/'judge-stage1-20261119';PROTOCOL=ROOT/'analysis/judge-singlecal-20261129/protocol.json'
def load(p):return json.loads(Path(p).read_bytes())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def key(s):return hashlib.sha256(s.encode()).hexdigest()
def digest(ids):return key(json.dumps(ids,separators=(',',':')))
def put(p,obj):
    p=OUT/p
    assert OUT in p.resolve().parents
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n');tmp.replace(p)
def update(stage,n,total,remaining=None,**extra):
    put('progress.json',dict(stage=stage,n=n,total=total,time=time.time(),ETA_seconds=remaining,formal_fit_steps=0,external_API_calls=0,gpu_uuid=os.environ.get('CUDA_VISIBLE_DEVICES') or None,**extra))
def guard():
    def audit(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):raise PermissionError('network disabled')
        if event!='open' or not isinstance(args[0],(str,os.PathLike,bytes)):return
        name=os.fsdecode(args[0]);p=Path(name).resolve()
        if ('judge_openai.env' in name or 'judge-independent-20261126/holdout.json' in name or '/receipts/' in name or '/stage-b/official/' in name):raise PermissionError('sealed data')
        if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND) and not name.startswith('/dev/') and OUT not in p.parents:raise PermissionError(name)
    sys.addaudithook(audit)
assert sha(PROTOCOL)=='a2ec5a4d6b7452f3c8c5ef6f9ab12298040c39f4a0d64aa22b6b91ed354561a5'
P=load(PROTOCOL); MODEL=Path(P['base']['path'])
sys.path.extend(map(str,[J,B/'src',OLD/'src',SR/'src']))
def data():
    from common import read_rows
    return read_rows(),load(B/'schedule.json')
def ctrl():
    p=ENG/'judge-continuous-20261123/cot/sample.json'
    controls=load(p)['controls'];lock=load(ENG/'judge-independent-20261126/checks/readout-lock.json')
    assert len(controls)==4 and controls==lock["controls"]
    return controls
def labelrow(r):return int(r['preference_strength']>0)
def pins():
    out={}
    for k,v in P['frozen_sources'].items():
        p=Path(v['path'])
        if k=='hh400':
            h=load(ENG/'judge-independent-20261126/checks/stage0.json')['holdout_sha256']
            assert p.is_file()
        else:h=sha(p)
        assert h==v['sha256'],k
        out[k]=dict(sha256=h,path=str(p),verification='sealed upstream attestation only; payload unopened' if k=='hh400' else 'actual bytes')
    return out
