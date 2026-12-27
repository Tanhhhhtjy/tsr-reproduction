from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
verify=read('checks/audit.json');t=read('checks/budget.json')
assert sha(R/'checks/budget.json')==verify['reviewed']['budget']
s=(R/'src/view.html').read_text()
model=dict(views=t['views'],boundary=[u['last_B']['both'] for u in t['limits']])
b=s.replace('__MODEL__',enc(model).decode()).encode()
p=R/'index.html'
if p.exists():assert p.read_bytes()==b
else:
 assert not(R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(b)
print(digest(b))

