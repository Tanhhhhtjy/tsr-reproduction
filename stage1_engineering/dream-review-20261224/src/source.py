from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent.parent
ENG=HERE.parent
HOME=ENG.parent
SUM={'fresh-20261216':'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',
 'peer-20261218':'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9',
 'polarity':'bc0cf191b91373228bb916b8dc359bfabaf6bea342c623e48c761ece71aab605',
 'multiplicity':'8d3c4c9cdbe160b696fd153413c5d31a023cc46df0b3ccefa26d0afc64e325c4',
 'fallback':'96a4b831eb905a7fc0651263e3540e01fdc06b99e7006347b14f369dbd5579d3',
 'crossover':'0ee4d8d70ddb1cdcf1af383f4cac4a5c74ae87e2567c352f341213828c00a6d5',
 'coverage':'4faf0cb49f2041471460b31383da698e2eb034c9fad09896425d5c4499e86cca',
 'coupling':'56934441c5c3771f74e0b73b723672a402a15d28fa8561cb237a1d524b780c74'}
seen={}
def h(v):
 return hashlib.sha256(v.encode() if isinstance(v,str) else v).hexdigest()
def get(p,expected):
 d=p.read_bytes()
 assert h(d)==expected,str(p)
 seen[str(p.relative_to(HOME))]=expected
 return d
def old(folder,name):
 p=ENG/('dream-'+folder+('' if '2026' in folder else '-20261224'))
 ledger=get(p/'SHA256SUMS',SUM[folder])
 snap={str(Path(row[66:])):row[:64] for row in ledger.decode().splitlines() if len(row)>=67}
 d=get(p/name,snap[name])
 return json.loads(d) if name.endswith('.json') else d.decode()
def peer(n):return old('peer-20261218','checks/'+n)
def fresh(n):return old('fresh-20261216','run/'+n+'.json')
def store(p,v):
 raw=(json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
 p=HERE/p
 if p.exists():assert p.read_bytes()==raw,p
 else:
  with p.open('xb') as f:f.write(raw)
 return h(raw)
assert __debug__
get(HOME/'analysis'/HERE.name/'SCOPE.md','553d17af2de812bf72c85205927a1d294a2dbbe20a5b850d1a284a02e5eb878d')
