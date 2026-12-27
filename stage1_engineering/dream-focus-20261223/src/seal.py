import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
verify();m=R/'SHA256SUMS';expected=set()
for line in m.read_text().splitlines():
 p=(R/line[66:]).resolve()
 assert (p.is_relative_to(R) or p.is_relative_to(A)) and p not in expected
 assert sha(p)==line[:64],p
 expected.add(p)
assert expected=={p for d in [R,A]for p in d.rglob('*')if p.is_file()and p!=m}
links=0
for d in (R,A):
 for md in d.glob('*.md'):
  for t in re.findall(r'\]\(([^)]+)\)',md.read_text()):
   ref=(d/t.split('#')[0]).resolve()
   assert ref.is_relative_to(P)and ref.exists(),ref
   links+=1
s=load('summary.json');p=load('progress.json')
assert s['verified']and p['complete']and s['route']==p['route']=='STOP_LOCAL_SUPPORT'
assert sha(R/'preregister.json')==s['pre']=='39114155e75d038c07f7f18fdd6ab5a2f5754ea8a7f74aaedd37789c8e789eda'
assert p['summary']==sha(R/'summary.json') and p['ledger']==sha(R/'resource-ledger.json')
for k,h in s['files'].items():assert sha(R/'checks'/(k+'.json'))==h
for f in ('stats','verified','lock'):
 z=load('checks/'+f+'.json')
 for k,h in z['inputs'].items():
  if k not in pins:bind(P/k,h)
  else:assert pins[k]==h
assert len(pins)==s['distinct_inputs']
for name,h in load('checks/lock.json')['source'].items():assert sha(R/'src'/name)==h
assert load('checks/stats.json')['script']==sha(R/'src/score.py')
assert load('checks/verified.json')['source']==sha(R/'src/independent.py')
print(dict(verified=True,files=len(expected),pins=len(pins),links=links,route=s['route']))

