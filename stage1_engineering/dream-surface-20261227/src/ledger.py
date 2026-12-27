from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys,itertools,functools,os
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;G=P/'analysis'/R.name
plan='0ceacbbb1a7510eb519c83166fa266ba578051f49bb06aa4cc80ffca48a8f96e'
PINS={'past':('past-matched-20261215','1685d150902ebf14677c5a23fc3e73bc586d184726f1b2998ef35174b4bbc73b'),
'slots':('dream-supply-20261216','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'),
'roles':('dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26'),
'op':('dream-opportunity-20261216','9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3'),
'base':('dream-disagreement-20261216','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26')}
def show(o):return (json.dumps(o,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dct(p):return json.loads(p.read_bytes())
pins={}
def record(p,d):
 assert p.resolve().is_relative_to(P) and sha(p)==d,p
 assert pins.setdefault(str(p.relative_to(P)),d)==d
 return p
record(G/'DECISION.md',plan)
def write(p,d):
 f=R/p;b=show(d)
 assert f.resolve().is_relative_to(R)
 if f.exists():assert f.read_bytes()==b,p
 else:
  with f.open('xb')as of:of.write(b)
 return sha(f)
@functools.lru_cache(None)
def files(k):
 name,z=PINS[k];p=E/name
 mm=record(p/'SHA256SUMS',z)
 return p,{str(Path(row[66:])):row[:64] for row in mm.read_text().splitlines()}
def past(k,file):
 d,m=files(k);return dct(record(d/(file+'.json'),m[file+'.json']))
PINS.update(shift=('dream-pair-shift-20261216','e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'),
stop=('dream-stop-invariance-20261227','bb788cc21f44a23da1e82b7a27fabcfdf2e628150aacb46361ac38a4d6420b8b'))
PINS.update(
 labels=('dream-label-cost-20261227','438446610c1be02ddcef5f0335bf9546d44d85bfaaa714f71e7d9441f56d3a77'),
 paths=('dream-path-mass-20261227','8700126e67f0e61ee5bbbdad0e00476a07f35f46d3b2666a96051ccf9b5bf777'),
 choice=('dream-choice-20261227','7a338a3f3625bd7fa6fbc82271c00d589da70104284e53683d709db71f0b12fa'))
token_hash='6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b'
