"""Read old hashes and vote classes. No answers and no reviews are exported."""
import hashlib,json,math,sys,os,functools,zlib
from pathlib import Path
from collections import Counter
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R=Path(__file__).resolve().parents[1]; P=R.parents[1]
PIN='e0b92491be6ad432bac32d5e4368dca845e82779088a44870c9bbabb0cdd4e88'
G=P/'analysis'/R.name
A='dream-envelope-20261223'; B='dream-roles-20261222';C='dream-history-read-20261216'
PINS={A:'33e8452692a4524d4524c01610e2710349757dfaaf0c87bc0a236c0d100bd698',
 B:'d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26',
 C:'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
 'dream-supply-20261216':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'}
ctrl=['H','B','M1_full','M1_body','short']
pl=['primary','uncut']
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def tag(p):return str(p.relative_to(P))
def dump(o):return (json.dumps(o,sort_keys=True,indent=1,ensure_ascii=False,allow_nan=False)+'\n').encode()
def save(rel,o):
 p=R/rel;assert p.resolve().is_relative_to(R)
 b=dump(o)
 if p.exists():assert p.read_bytes()==b,rel
 else:
  with p.open('xb')as f:f.write(b)
 return digest(b)
def load(rel):return json.loads((R/rel).read_bytes())
def script(s):return sha(R/'src'/(s+'.py'))
pins={}
def verify(p,h):
 assert p.resolve().is_relative_to(P)and sha(p)==h,p
 assert pins.setdefault(tag(p),h)==h
 return p
verify(G/'DECISION.md',PIN)
@functools.lru_cache(None)
def manifest(group):
 m=verify(R.parent/group/'SHA256SUMS',PINS[group])
 return {str(Path(x[66:])):x[:64]for x in m.read_text().splitlines()}
def file(group,name):
 return verify(R.parent/group/name,manifest(group)[name])
def old(group,name):return json.loads(file(group,name+'.json').read_bytes())
def envelope(s):return old(A,'checks/'+s)
def basic():
 plan=envelope('lock'); v=envelope('vectors'); before=envelope('bounds')
 assert len(v)==138 and sum(len(i['items'])for i in v)==1618
 assert sum(i['uncut']for i in v)==127
 assert plan['independently_confirmed'] and plan['no_grading_in_enumeration'] and plan['utc']<before['utc']
 assert before['selection_seal']==sha(file(A,'checks/lock.json'))
 assert envelope('binding')['vectors']==sha(file(A,'checks/vectors.json'))
 assert old(B,'checks/vote-audit')['verified']and old(B,'checks/independent')['verified']
 return v,plan['outputs'],before['results']
def raw(outputs,n,mode):
 for units in sorted(outputs):
  data=zlib.decompress(file(A,'checks/'+units+'-'+mode+'.z').read_bytes())
  spec=outputs[units][mode]
  assert len(data)==spec['size']*n and digest(data)==spec['sorted_selector_sha']
  yield data
def rowkeys(items):
 return [[a['answer']for a in g['items']]for g in items]
def opaque(g,s='topic'):
 return digest(('PAIR-CHECK-v1/'+s+'/'+g['i']+'/'+'/'.join(a['answer']for a in g['items'])).encode())
def catalog(v):
 # No scores, review fields or response text. These IDs are for the sealed archive only.
 return [dict(id=opaque(g),alternatives=sorted(a['answer']for a in g['items']))for g in v]
