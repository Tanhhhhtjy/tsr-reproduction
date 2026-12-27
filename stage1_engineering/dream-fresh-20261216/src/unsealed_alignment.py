"""A single operator-requested correction before seal. Do not affect any other record."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
id='576ad52016'
d=R/'review'/id
p=d/'progress.json'
copies=R/'private'/'alignment'
f=copies/'unsealed.json'
keys=[i['id'] for i in read(d/'packet.json')]
assert len(keys)==60 and hfile(d/'packet.json')==read(R/'checks/q5-pack.json')['seats'][id]['sha256']
if sys.argv[1:] == ['preserve']:
 assert not f.exists() and not (d/'receipt.json').exists() and not (d/'votes.json').exists()
 b=read(p)
 assert set(keys)-set(b)=={keys[53]} and all(b[keys[i]][0]=='N' for i in [50,51,52])
 copies.mkdir(mode=0o700)
 with f.open('xb') as w:w.write(p.read_bytes())
 assert hfile(f)==hfile(p)
 c={k:v for k,v in b.items() if k not in keys[50:53]}
 assert len(c)==56 and not (d/'receipt.json').exists()
 write(p,c,False)
 write(R/'logs/unsealed-alignment.json',dict(utc=utc(),seat=id,packet=hfile(d/'packet.json'),before=hfile(f),after=hfile(p),source=hfile(Path(__file__)),reason='The reviewer reported omitting item 50 in the unsealed partial entry, shifting its three subsequent reasons. Preserve 59-entry original, return exactly 50 to 53 to same reviewer via frozen reader. No other items reopened, no source or other reviews disclosed. No decision changes allowed.'))
 print('Remaining only 50 to 53, no reader code change')
elif sys.argv[1:]==['verify']:
 meta=read(R/'logs/unsealed-alignment.json')
 assert meta['before']==hfile(f) and meta['source']==hfile(Path(__file__))
 before=read(f);now=read(d/'votes.json')
 assert len(now)==60 and now==read(p) and hfile(d/'votes.json')==read(d/'receipt.json')['votes']
 assert all(before[x]==now[x] for x in keys[:50]+keys[54:])
 assert all(before[keys[i]]==now[keys[i+1]] for i in (50,51,52))
 assert all(now[keys[i]][0]=='N' for i in range(50,54))
 write(R/'checks/alignment.json',dict(seat=id,prior_unchanged=56,successful_realignment=3,previously_missing=1,decision_changes=0,source=hfile(Path(__file__)),event=hfile(R/'logs/unsealed-alignment.json'),sealed=hfile(d/'votes.json')))
 print('All reasons realigned, all verdicts preserved')
else:raise ValueError
