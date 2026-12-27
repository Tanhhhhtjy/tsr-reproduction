from pathlib import Path
import sys,os,json,hashlib,math,itertools
from collections import Counter,defaultdict
from fractions import Fraction as Q
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
F=E/'dream-fresh-20261216';L=E/'dream-length-20261216';V=E/'dream-peer-20261218';T=E/'dream-ties-20261221'
pins={F:'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',L:'ab30774e70a7233a8734f41d365222c513d1c74bba0456dc646a49feb43a8a0e',V:'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9',T:'eaa935b24324ffb58818279f00252965bcf0afd8f52e4122f8703a38642fc060'}
def h(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def f(p):return h(p.read_bytes())
def get(s):return json.loads((R/s).read_bytes())
def compact(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def save(key,v,pretty=True):
 p=R/key
 b=((json.dumps(v,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False) if pretty else compact(v))+'\n').encode()
 if p.is_file():assert b==p.read_bytes(),key
 else:
  with p.open('xb') as z:z.write(b)
 return h(b)
files={};sources={}
def load(root,name):
 if root not in files:
  m=root/'SHA256SUMS';assert f(m)==pins[root],str(root)
  sources[str(m.relative_to(P))]=pins[root]
  files[root]={str(Path(l[66:])):l[:64] for l in m.read_text().splitlines() if l}
 p=root/name;c=p.read_bytes()
 assert h(c)==files[root][name],name
 sources[str(p.relative_to(P))]=h(c)
 return json.loads(c) if name.endswith('.json') else c
def rel(p):return str(p.relative_to(P))
def head():return {'plan':{rel(A/name):f(A/name) for name in ['DECISION.md','CHECKS.md']},'helpers':f(R/'src/base.py')}

