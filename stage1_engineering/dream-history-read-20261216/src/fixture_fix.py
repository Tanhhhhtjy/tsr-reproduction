"""Logged correction to the expected token list only for the artificial negative control."""
import sys,difflib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));from common_d import *
protocol()
assert not list((R/'raw').iterdir())
assert read(R/'progress.json')['stage']=='TECHNICAL_HOLD'
paths={}
for file in ('worker.py','drive.py','run.sh'):
 f=R/'src'/file;src=f.read_text()
 if file=='worker.py':
  old='assert token.tolist()==[y for t in ts for y in t[p:]]'
  new='assert token.tolist()==[((y+37)%128000 if perturb and j==3 else y) for t in ts for j,y in enumerate(t[p:])]'
  assert src.count(old)==1
  out=src.replace(old,new)
  layout=read(R/'inputs/layouts.json')
  for a,z in layout.items():
   p=len(z['prefix']);ts=[z['prefix']+v['suffix'] for v in z['candidates']]
   for perturb in (False,True):
    flat=[list(t) for t in ts]
    if perturb:
     for t in flat:t[p+3]=(t[p+3]+37)%128000
    expect=[((y+37)%128000 if perturb and j==3 else y) for t in ts for j,y in enumerate(t[p:])]
    assert expect==[y for t in flat for y in t[p:]]
    assert (expect!=[y for t in ts for y in t[p:]])==perturb
 else:
  out=src.replace('src/worker.py','src/worker_p1.py').replace('src/drive.py','src/drive_p1.py').replace('logs/controller.exit','logs/controller-p1.exit')
 dest=f.with_name(f.stem+'_p1'+f.suffix)
 if dest.exists():assert out==dest.read_text()
 else:dest.write_text(out)
 paths[str(dest.relative_to(R))]=hfile(dest)
 print(''.join(difflib.unified_diff(src.splitlines(True),out.splitlines(True),fromfile=f.name,tofile=dest.name)))
write(R/'checks/fixture-patch.json',dict(utc=utc(),original=read(R/'progress.json'),original_ledger=read(R/'resource-ledger.json'),raw_inputs_written=0,tests_passed=2*len(layout),code=paths,script=hfile(__file__),frozen_protocol=hfile(R/'protocol.json'),change='Expected list now includes exactly the one perturbed token for the no-future negative fixture. No model path, scores, estimators or gates changed.'))
with (R/'checks/fixture-patch.sha256').open('x') as f:
 for p,h in paths.items():print(h+'  '+p,file=f)
