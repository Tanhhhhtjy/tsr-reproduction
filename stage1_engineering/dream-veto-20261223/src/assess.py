"""Evaluate a future, fully sealed set of decisions using old tickets. Reads CPU-only; output to stdout."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decision import *
def flat(obj):
 d={}
 for k,v in obj:
  if k in d:raise ValueError('duplicate')
  if type(v)!=bool:raise ValueError('pass must be JSON true/false')
  d[k]=v
 return d
def run(p,digest):
 assert p.is_file() and sha(p)==digest
 fixed=read('checks/binding.json')
 assert fixed['blind']==sha(R/'checks/request-index.json') and fixed['rows']==sha(R/'checks/decks.json')
 bits=json.loads(p.read_bytes(),object_pairs_hook=flat)
 assert set(bits)==set(read('checks/request-index.json'))
 out=evaluate(read('checks/decks.json'),bits)
 assert sha(p)==digest
 return dict(dev_only=True,input_sha256=digest,request_index=fixed['blind'],diagnostic=out)
if __name__=='__main__':
 import argparse
 opt=argparse.ArgumentParser(description=__doc__)
 opt.add_argument('sealed',type=Path);opt.add_argument('sha256')
 arg=opt.parse_args()
 print(enc(run(arg.sealed,arg.sha256)).decode())

