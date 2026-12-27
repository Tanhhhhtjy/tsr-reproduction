from pathlib import Path
import sys,os,re,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from order import R,A,sha,store
rd=lambda p:json.loads((R/p).read_bytes())
assert rd('checks/independent.json')['verified']and rd('checks/independent.json')['summary']==sha(R/'summary.json')
D=rd('checks/dual.json');t=rd('checks/hide-both.json')
assert t['inputs']==sha(R/'checks/dual.json') and t['script']==sha(R/'src/hide2.py')
assert set(D)==set(t['by_source'])
assert all(v==D[i]['tests']['single']['infer'][k]for i,z in t['by_source'].items()for k,v in z.items())
assert len(D)==139
links=[]
for f in [*A.glob('*.md'),*R.glob('*.md')]:
 for ref in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  assert (f.parent/ref.split('#')[0]).exists(),(f,ref)
  links.append(ref)
assert len(links)>=14
store('checks/completion.json',dict(gpu=0,api=0,training=0,new_votes=0,links=len(links),cases=len(D),having_BH_does_not_change_any_R_prediction_with_both_edges_hidden=278,
    tables=sha(R/'summary.json'),review=sha(R/'checks/independent.json'),both=sha(R/'checks/hide-both.json')))
files=sorted(p for p in [*A.rglob('*'),*R.rglob('*')]if p.is_file()and p.name!='SHA256SUMS')
listing=''.join(sha(p)+'  '+os.path.relpath(p,R)+'\n' for p in files)
p=R/'SHA256SUMS'
if p.exists():assert p.read_text()==listing
else:
 with p.open('x')as f:f.write(listing)
print('verified',len(files),'items',len(links),'links',sha(p))
