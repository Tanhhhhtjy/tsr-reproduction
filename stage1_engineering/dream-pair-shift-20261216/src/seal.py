"""Perform completion checks and seal all non-key evidence; final output is aggregate only."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
s=read(R/'summary.json');u=read(R/'checks/independent.json');assert u.get('verified',u.get('passed')) and u['summary']==hfile(R/'summary.json')
assert s['protocol']==hfile(R/'protocol.json')==read(R/'freeze.json')['sha256']
assert not (R/'SHA256SUMS').exists()
for k in re.findall(r'\]\(([^)]+)\)',(R/'REPORT.md').read_text()):
 assert (R/k.split('#')[0]).is_file(),k
stamp=dict(utc=utc(),stage='COMPLETE',route=s['route'],training=0,api=0,gpu_seconds=s['gpu_seconds'],summary=hfile(R/'summary.json'),report=hfile(R/'REPORT.md'),verified=hfile(R/'checks/independent.json'))
if R.name.startswith('dream-opportunity'):
 assert s['reviewed']==974
 stamp.update(sealed=20,votes=974,total_pairs=487)
write(R/'completion.json',stamp);write(R/'progress.json',stamp,False)
with (R/'logs/progress.jsonl').open('a') as f:print(json.dumps(stamp),file=f)
lines=[]
for p in sorted(R.rglob('*')):
 name=p.relative_to(R)
 if not p.is_file() or name.parts[0]=='work' or '__pycache__' in name.parts or p.suffix in ['.lock','.pyc','.key']:continue
 assert not p.is_symlink() and '\n' not in str(name)
 lines.append(hfile(p)+'  '+str(name)+'\n')
(R/'SHA256SUMS').write_text(''.join(lines))
print(len(lines),hfile(R/'SHA256SUMS'))
