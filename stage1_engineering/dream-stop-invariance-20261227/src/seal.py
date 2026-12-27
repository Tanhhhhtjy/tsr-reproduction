from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from extract import *
a=read('checks/independent.json');b=read('checks/independent-footprint.json')
assert a['verified']and b['verified']and a['summary']==digest(R/'summary.json') and b['raw']==digest(R/'checks/footprint.json')
links=[]
for f in [*A.glob('*.md'),*R.glob('*.md')]:
 for ref in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  assert (f.parent/ref.split('#')[0]).exists(),(f,ref)
  links.append(ref)
assert len(links)>20
put('checks/completion.json',dict(gpu=0,api=0,training=0,outputs=0,links=len(links),scope='offline conditional log probs and completion masks, no weights loaded',losses=digest(R/'checks/independent.json'),footprint=digest(R/'checks/independent-footprint.json')))
files=sorted(p for p in [*A.rglob('*'),*R.rglob('*')]if p.is_file()and p.name!='SHA256SUMS')
listing=''.join(digest(p)+'  '+os.path.relpath(p,R)+'\n' for p in files)
p=R/'SHA256SUMS'
if p.exists():assert p.read_text()==listing
else:
 with p.open('x')as f:f.write(listing)
print('verified',len(files),'items',len(links),'links',digest(p))
