from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
PINS['old']=('dream-bridge-20261221','ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf')
b=past('old','checks/cross-rows')
v=dct(record(R/'checks/roots.json',dct(record(R/'summary.json','385c9184be680e16fc6692fca5af092af34604e410e34aaf8f65c233760d5a33'))['rows']))['by']
ct=Counter()
for i,r in v.items():
 s=b[int(i)];assert int(i)==int(s['i']) and s['D1']['s']==r['origin']
 if not r['aux']['more']:continue
 ct[(s['g'],r['origin'],r['aux']['all_same'],r['aux']['earlier'])]+=1
assert sum(ct.values())==20
jsonable=[dict(status=k[0],source=k[1],same_only=k[2],preserved=k[3],count=n)for k,n in sorted(ct.items())]
print(write('checks/origins.json',dict(items=jsonable,inputs=pins,source=sha(Path(__file__)))))
