"""Only anonymous order and vote metadata are admitted. No free text or weights."""
import os,sys,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;A=R.parents[1]/'analysis'/R.name
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(13)
def dh(b):return hashlib.sha256(b).hexdigest()
def sha(p):return dh(p.read_bytes())
assert sha(A/'DECISION.md')=='2070eaa30fa9facb954e224595e14bdc48e9c1331422b1275e1f81462b9b7e84'
def save(f,value):
    p=R/f
    b=(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
    if p.exists():assert b==p.read_bytes(),p
    else:
        assert not (R/'SHA256SUMS').exists()
        with p.open('xb')as file:file.write(b)
    return sha(p)
def rd(f):return json.loads((R/f).read_bytes())
