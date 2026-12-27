import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
plan()
assert not list((R/'raw').iterdir())
bind(R/'checks/D-binding.json','d1221edfbb6e5575e33d806ae893148c131dd75ef3ba91b6fa45bd4b340d6fa6')
d=old(U,'protocol.json')
items=['inputs/definition.json','inputs/D.json','checks/D-binding.json','private/D.json','../../analysis/'+R.name+'/DECISION.md']+[str(p.relative_to(R))for p in (R/'src').glob('*.py')]
out={k:d[k]for k in ('max_cores','batch_tokens','batch_size','precision','deterministic','witness','witness_max_logit_diff','witness_max_L_diff','device','no_protected','training','draft_generation','no_external','formula','definition')}
out.update(status='LOCKED_SINGLE_RESPONSE_RELATIVE_CONTROLS',bindings={k:sha(R/k)for k in items},old=orig[U],upstream=sha(U/'protocol.json'),inputs='only pre-existing synthetic B answers on the two single-correct worlds',new=256,existing=256,technical_slots=2,rank={'order':['A in A','B in A','A in B','B in B'],'gates':'readable>=122/128, both domains>=61/64, rank exactly in both worlds>=22/32 per domain. No ties as wins. Stop before any further studies.'})
key=save('protocol.json',out)
save('freeze.json',dict(sha256=key,utc=now(),raw_empty=True))
assert protocol()==out
print(key)
