"""Pre-join check of the anonymization. Uses no votes."""
from pathlib import Path
import hashlib,hmac,json
R=Path(__file__).resolve().parents[1]
def read(x):return json.loads((R/x).read_bytes())
def sig(key,msg):return hmac.new((R/'run'/(key+'.key')).read_bytes(),msg.encode(),hashlib.sha256).hexdigest()
manifest=read('checks/pack.json')
keys=read('run/unique.json')
maps=read('run/mapping.json')
seq={};names=set()
for seat in ['a','b']:
 stream=[]
 for k in range(3):
  name=seat+str(k);p='review/'+name+'/packet.json'
  a=read(p)
  assert set(maps[name])=={b['id'] for b in a}
  assert hashlib.sha256((R/p).read_bytes()).hexdigest()==manifest['blind'][name]['sha256']
  for raw in a:
   sid=maps[name][raw['id']]
   assert set(raw)=={'id','prompt','answer'} and raw==dict(id=sig('blind-'+seat,sid)[:24],**keys[sid])
   assert raw['id'] not in names
   names.add(raw['id']);stream.append(sid)
 assert stream==sorted(keys,key=lambda k:sig('order-'+seat,k))
 seq[seat]=stream
assert seq['a']!=seq['b'] and len(names)==len(keys)*2==1116
result=dict(full_coverage_per_stream=len(keys),distinct_blind_ids=len(names),permitted_fields=['id','prompt','answer'],independent_permutations=True,all_text_exact=True,unblinded=False)
p=R/'checks/blind-packets.json'
if p.exists():assert read(p)==result
else:p.write_text(json.dumps(result,indent=1)+'\n')
print(result)

