import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
old=R.parent
p=read(old/'protocol.json')
assert hfile(old/'protocol.json')==read(old/'freeze.json')['sha256']=='f0b233a542e1598dcacec1ca6fb68cfa731d9c581c27b42db1845e7504238ea5'
assert not (old/'raw/answers.json').exists() and not (old/'checks/audit-seals.json').exists()
assert hfile(old/'raw/notes.json')==read(old/'checks/notes-seal.json')['notes']
write(R/'checks/assets.json',read(old/'checks/assets.json'))
z=read(old/'raw/notes.json')['rows']
assert len(z)==114 and len(set(x['id'] for x in z if x['finish']=='stop'))==4 and all(x['text'].strip() and not any(res in x['text'] for res in ['<<<','>>>','<|']) for x in z)
write(R/'checks/binding.json',dict(passed=True,cap=110,reuse=4,previous=read(old/'checks/binding.json')))
p.update(review=dict(review=[['iris','cedar'],['chime','cloud']]),change='Exploratory secondary diagnosis. Only change: use full visible note even when token limit. Only 110 altered requests before safety withdrawals, same paired seed, reuse unchanged outputs and votes incl any exact same text. Do not select by quality.',parent=hfile(old/'protocol.json'),notes_generation=False)
p['notes']['fallback']='transfer full observed note including capped text'
for f in [old/'protocol.json',old/'raw/notes.json',old/'checks/notes-tokens.json',P/'analysis'/old.name/'CAP_SUPPLEMENT.md',*(R/'src').glob('*.py'),*(R/'review').glob('*.md'),R/'checks/assets.json',R/'checks/binding.json']:p['pins'][str(f.relative_to(P))]=hfile(f)
write(R/'protocol.json',p);assert p['state']=='FROZEN'
write(R/'freeze.json',dict(sha256=hfile(R/'protocol.json'),utc=utc(),condition='after caps, before joining notes votes and before first answers'))
assert protocol()==p
print(read(R/'freeze.json'))
