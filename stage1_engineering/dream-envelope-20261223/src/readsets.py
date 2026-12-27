"""Sealed selector vectors, with no outcome-dependent model identities."""
import sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def locked():
 x=inputs()
 h=get('checks/lock.json')
 assert h['independently_confirmed']and h['no_grading_in_enumeration']
 for p,v in h['verified_pins'].items():check(P/p,v)
 return x
def readset(unit,scope,n):
 b=zlib.decompress((R/'checks'/(unit+'-'+scope+'.z')).read_bytes())
 d=get('checks/lock.json')['outputs'][unit][scope]
 assert len(b)==n*d['size'] and hashlib.sha256(b).hexdigest()==d['sorted_selector_sha']
 assert not any(b[:n])
 return b
def take(scope,n,unit=None):
 if unit:return readset(unit,scope,n)
 union=set()
 for k in units:
  raw=readset(k,scope,n)
  union.update(raw[t:t+n]for t in range(0,len(raw),n))
 return b''.join(sorted(union))
def binom95(gain,loss):
 d=gain+loss
 return gain>loss and 20*sum(math.comb(d,k)for k in range(gain,d+1)) <= 2**d

