"""Read-only access to public code, training metadata and pre-screened numerical archives."""
import sys,os,hashlib,json
from pathlib import Path
assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.environ['CUDA_VISIBLE_DEVICES']==''
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name;C=R/'checks'
assert Path.cwd()==R and R.name=='dream-exposure-20261221'
ROOT=E/'judge-stage1-20261119/rebuild';B=ROOT/'run';LIB=ROOT/'env/lib/python3.10/site-packages'
PIN='51fed12419785d78c90623794a10bf43dcb67d8b70e7e69ee98ef79102bd6edc'
sha=lambda b:hashlib.sha256(b).hexdigest()
files={};idx={}
def take(p,expect=None):
    b=p.read_bytes()
    z=sha(b);f=str(p.relative_to(P)if p.is_relative_to(P)else p)
    if expect:assert z==expect,f
    assert files.setdefault(f,z)==z
    return b
take(A/'DECISION.md',PIN)
ORIG=json.loads(take(ROOT/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'))
def origin(name):return take(B/name,ORIG[name])
def final(name):
    m=json.loads(origin('models/Mf1/.done.json'))
    return json.loads(take(B/'models/Mf1'/name,m['files'][name]))
def load(t):return json.loads((C/(t+'.json')).read_bytes())
def make(t,x):
    data=(json.dumps(x,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    dst=C/(t+'.json')
    if not dst.exists():
        with dst.open('xb')as f:f.write(data)
    assert dst.read_bytes()==data,t
    return sha(data)
archives={
  'pair-shift':'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',
  'length':'ab30774e70a7233a8734f41d365222c513d1c74bba0456dc646a49feb43a8a0e',
  'history-read':'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
  'direction':'1200bc0554d5dcc205ccb868525679fa5e7cb2fefc6db50bec371838f2acc6c6',
  'bridge':'ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf',
  'supply':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
  'opportunity':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3'}
def old(k,t,binary=False):
    assert k in archives and not(t.startswith('/') or '..'in t)
    p=E/('dream-'+k+('-20261221'if k in ('direction','bridge')else '-20261216'))
    if k not in idx:
        lines=take(p/'SHA256SUMS',archives[k]).decode().splitlines()
        idx[k]={path.removeprefix('./'):h for h,path in [l.split(maxsplit=1)for l in lines]}
    b=take(p/t,idx[k][t])
    return b if binary else json.loads(b)
def scripts(*names):
    return {x:sha((R/'src'/x).read_bytes())for x in ('io_cpu.py',*names)}

