from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
freeze();idx=R/'SHA256SUMS';paths=set()
for l in idx.read_text().splitlines():
 p=(R/l[66:]).resolve()
 assert (p.is_relative_to(A)or p.is_relative_to(R))and sha(p)==l[:64]and p not in paths,p
 paths.add(p)
assert {f for root in [A,R] for f in root.rglob('*') if f.is_file()and f!=idx}==paths
n=0
for root in (A,R):
 for f in list(root.glob('*.html'))+list(root.glob('*.md')):
  for t in re.findall(r'href="([^"]+)"' if f.suffix=='.html'else r'\]\(([^)]+)\)',f.read_text()):
   p=(root/t.split('#')[0]).resolve()
   assert p.is_relative_to(P)and p.exists(),p
   n+=1
s=read('summary.json');prog=read('progress.json')
for k,h in s['files'].items():assert h==sha(R/'checks'/(k+'.json'))
for k,h in s['code'].items():assert h==sha(R/'src'/k)
for j in ['binding','bounds','audit']:
 for k,h in read('checks/'+j+'.json')['inputs'].items():bind(P/k,h)
assert s['archive_inputs']==len(pins) and prog['complete']and prog['route']==s['route']=='NO_WARNING_ONLY_QUEUE'and s['counts']==166880
assert sha(R/'summary.json')==prog['summary'] and sha(R/'resource-ledger.json')==prog['ledger']
assert all(read('resource-ledger.json')[k]==0 for k in ('training_steps','GPU_seconds','new_answers','new_votes','API_calls'))
assert read('checks/display.json')['page']==sha(R/'index.html')
print(dict(complete=True,files=len(paths),links=n,upstream=len(pins),route=s['route']))

