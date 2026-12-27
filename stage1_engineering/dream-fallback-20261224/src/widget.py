import os,sys,json,hashlib
from fractions import Fraction as F
from pathlib import Path
assert sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
r=json.loads((R/'checks/rows.json').read_bytes());stats=json.loads((R/'checks/stats.json').read_bytes())
payload={}
for name,rows in r.items():
 d=stats[name]
 def values(pol):
  return sorted(int(F(z['alt'].count('Y') if not pol else len(z['alt'])-z['alt'].count('Y'),len(z['alt']))*60)for z in rows.values()if z['alt'] and ((z['first']=='Y')==pol))
 def pref(a):return [sum(a[:j])for j in range(len(a)+1)]
 a=values(False);b=values(True)
 payload[name]=dict(n=d['n'],selected=d['selected'],ng=len(a),nl=len(b),up=pref(a),down=pref(b),risk=d['loss']['at_least_one'],none=d['gain']['no_change'])
template=(R/'src/widget.html').read_text()
t=template.replace('__PAYLOAD__',json.dumps(payload,sort_keys=True,separators=(',',':'))).encode()
p=R/'index.html'
if p.exists():assert p.read_bytes()==t
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(t)
print('widget',len(t),hashlib.sha256(t).hexdigest())
