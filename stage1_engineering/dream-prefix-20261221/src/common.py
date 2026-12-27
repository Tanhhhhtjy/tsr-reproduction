"""Local only. All hashes bind content, never path timestamps. No model calls."""
from pathlib import Path
import sys,os,json,hashlib
R=Path(__file__).resolve().parents[1]
E=R.parent
A=E.parent/'analysis'/R.name
B=E/'judge-stage1-20261119/rebuild'
D=B/'run'
S=B/'src/frozen/src'
X=E/'dream-bridge-20261221'
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
pins={}
def h(b):
    return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()
def take(f,want=None):
    b=f.read_bytes()
    v=h(b)
    if want: assert v==want,f
    pins[str(f.relative_to(E.parent))]=v
    return b
def save(k,v,compact=False):
    f=R/'checks'/(k+'.json') if k!='summary' else R/'summary.json'
    b=(json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,**(dict(separators=(',',':')) if compact else dict(indent=2)))+'\n').encode()
    if not f.exists():
        with f.open('xb') as g:g.write(b)
    assert f.read_bytes()==b,f
def read(k):
    return json.loads(take(R/'checks'/(k+'.json')))
take(A/'DECISION.md','69a208e104bba39054f9832e0adda315f649aa6c33b9d30240c292de17610a75')
M=json.loads(take(B/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'))
def raw(k):
    return take(D/k,M[k])
def archive(l):
    k='data/iter1/1_'+dict(C='chosen',P='rejected',F='future')[l]+'_judgement.json'
    x=json.loads(raw(k))
    assert len(x)==5000
    return x
def ref():
    f={row[66:].removeprefix('./'):row[:64] for row in take(X/'SHA256SUMS','ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf').decode().splitlines()}
    k='checks/cross-rows.json'
    return json.loads(take(X/k,f[k]))
def pin_source():
    for file,want in [
      ('score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9'),
      ('length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8'),
      ('build_pairs.py','2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e'),
      ('tsr_shard.py','0a566964842310b48d0ed779c1f10bc6f1cf716130cfa89d9912099c0ee8de93')]:
        take(S/file,want)
    take(B/'src/run_chain.py','8ff9eff13c2346292b1428aa7d95d8ac0513f7d5ccc7022de5e8b2b89b484abb')
    sys.path.insert(0,str(S))
