import json,os,hashlib
from pathlib import Path
os.umask(0o077);C=Path(__file__).resolve().parents[1]
s=[x.split() for x in (C/'logs/returns.txt').read_text().splitlines() if x.strip()]
assert len(s)==len(dict(s))==16
meta=json.loads((C/'protocol.json').read_bytes())
assert set(dict(s))==set(meta['packets'])
for seat,h in s:
 r=C/'review'/seat
 assert h==hashlib.sha256((r/'votes.json').read_bytes()).hexdigest()
 rec=json.loads((r/'receipt.json').read_bytes())
 assert meta['packets'][seat]['sha256']==rec['packet'] and rec['votes']==h
out=C/'checks/hashes.json'
if out.exists():assert json.loads(out.read_bytes())==dict(s)
else:out.write_text(json.dumps(dict(s),indent=1,sort_keys=True)+'\n')
print('16 seat signatures verified')
