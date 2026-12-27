"""File locations and runtime controls. Model worker does not import source annotations."""
from pathlib import Path
import sys,json,os,time,hashlib,datetime,re
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
D=P/'analysis'/R.name
B=E/'judge-stage1-20261119/rebuild'
PY=B/'env/bin/python';M=B/'run/models/M1'
A=['instrument','development']
def read(p):return json.loads(Path(p).read_bytes())
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(s):return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()
def hfile(p):
    t=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**23),b''):t.update(b)
    return t.hexdigest()
def write(p,a,immutable=True):
    p=Path(p);assert p.resolve().is_relative_to(R)
    b=(json.dumps(a,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
    if immutable and p.exists():
        assert p.read_bytes()==b,p
        return
    w=p.with_name('.'+p.name+'.'+str(os.getpid()))
    with w.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    w.replace(p)
def receipt(a):return R/'raw'/(a+'.json')
def progress(stage,**kw):
    d=dict(utc=utc(),stage=stage,training=0,api=0,**kw)
    write(R/'progress.json',d,False)
    with (R/'logs/progress.jsonl').open('a') as f:print(json.dumps(d),file=f)
def protocol():
    p=R/'protocol.json';lock=read(R/'freeze.json')
    assert hfile(p)==lock['sha256']
    doc=read(p)
    assert doc['state']=='FROZEN'
    for rel,v in doc['code_and_inputs'].items():
        assert (R/rel).resolve().is_relative_to(R)
        assert hfile(R/rel)==v,rel
    assert hfile(D/'DECISION.md')==doc['plan']
    return doc
def anchor(a):
    return a.replace(' ', '').lower()
def direction(i,c):
    if i in c['Y']:return 'Y'
    if i in c['N']:return 'N'
    return 'U'

