"""Byte-pinned CPU archive reader. No model imports or content decoding."""
import os,sys,json,hashlib
from pathlib import Path
assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.environ['CUDA_VISIBLE_DEVICES']==''
R=Path(__file__).resolve().parents[1]; E=R.parent; P=E.parent; C=R/'checks'; A=P/'analysis'/R.name
assert Path.cwd()==R and R.name=='dream-direction-20261221'
PIN='4b6981ccb12c7c612e6c345c36a85b643d29403b6604700cc8c34ead0099a427'
MAN={
 'bridge':'ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf',
 'pair-shift':'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',
 'history-read':'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
 'opportunity':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 'disagreement':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 'supply':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 'claim':'482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6'}
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={};tables={}
def readpin(p,expected):
    z=p.read_bytes();assert sha(z)==expected,str(p)
    inputs[str(p.relative_to(P))]=expected
    return z
readpin(A/'DECISION.md',PIN)
def raw(key,name):
    assert key in MAN and not (name.startswith('/')or '..'in name)
    root=E/('dream-'+key+('-20261221' if key in ['bridge','claim'] else '-20261216'))
    if key not in tables:
        old=readpin(root/'SHA256SUMS',MAN[key]).decode().splitlines()
        tables[key]={p.removeprefix('./'):v for v,p in [r.split(maxsplit=1)for r in old]}
        assert len(old)==len(tables[key])
    return readpin(root/name,tables[key][name])
def source(k,f):return json.loads(raw(k,f))
def load(k):return json.loads((C/k).read_bytes())
def put(k,x):
    t=(json.dumps(x,sort_keys=True,indent=1,allow_nan=False,ensure_ascii=False)+'\n').encode()
    p=C/k
    if not p.exists():
        with p.open('xb')as f:f.write(t)
    assert p.read_bytes()==t,k
    return sha(t)
def code(*names):
    return {n:sha((R/'src'/n).read_bytes())for n in ('common.py',)+names}
def verify_signals():
    w=load('sealed.json')
    assert w['code']==code('signals.py') and w['decision']==PIN and w['manifests']==MAN
    return json.loads(readpin(C/'signals.json',w['signals']))

