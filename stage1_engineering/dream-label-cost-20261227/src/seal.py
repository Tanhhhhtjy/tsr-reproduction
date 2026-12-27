from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
a=read('checks/independent.json')
assert a['verified']and a['summary']==sha('summary.json')
markers=[]
for f in [*A.glob('*.md'),*R.glob('*.md')]:
 for ref in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  assert(f.parent/ref.split('#')[0]).exists(),(f,ref)
  markers.append(ref)
assert len(markers)>20
save('checks/completion.json',dict(gpu=0,api=0,computed='archived arrays, file joins and bounded label accounting only',research_reviewers=0,new_models=0,training=0,n_links=len(markers),link_status='exist',input=sha(R/'inputs/endpoint.json'),secondary=sha(R/'checks/independent.json'),boundary=sha(R/'checks/paired-boundaries.json'),code_locations=sha(R/'checks/source-locations.json'),full_scope='old direct votes on 139 D1 comparisons with direct H / R records'))
files=sorted(p for p in [*A.rglob('*'),*R.rglob('*')]if p.is_file()and p.name!='SHA256SUMS')
listing=''.join(sha(p)+'  '+os.path.relpath(p,R)+'\n' for p in files)
p=R/'SHA256SUMS'
if p.exists():assert p.read_text()==listing
else:
 with p.open('x')as f:f.write(listing)
print('verified',len(files),'items',len(markers),'links',sha(p))
