"""The blinded seat return and exact packet definition must agree. Never print votes."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
records=[json.loads(x) for x in (R/'logs/review-returns.jsonl').read_text().splitlines()]
assert len(records)==len({n['agent'] for n in records})==len({n['seat'] for n in records})==len({n['votes'] for n in records})
registry={n['seat']:n for n in records}
k=collections.Counter();used=set();target=0
for f in sorted((R/'checks').glob('*-pack.json')):
 conf=read(f);label=f.name.split('-')[0];domain=label[0];target+=conf['total']
 assert set(conf['seats'])==set(sum(conf['teams'],[]))
 for name,d in conf['seats'].items():
  assert name not in used;used.add(name)
  if name not in registry:continue
  meta=registry[name];p=R/'review'/name;x=read(p/'receipt.json')
  assert x['votes']==meta['votes']==hfile(p/'votes.json') and meta['votes'].startswith(meta['signature_prefix'])
  assert x['complete'] and x['n']==meta['count']==d['n']
  assert hfile(p/'packet.json')==x['packet']==d['sha256'] and meta['isolation']=='fork none'
  k[domain]+=meta['count']
assert set(registry)<=used
print('Sealed seats %d/%d. Reviewed %d/%d. Counts'%(len(records),len(used),sum(k.values()),target),dict(k))
if sys.argv[1:]==['--complete']:
 assert len(registry)==len(used) and sum(k.values())==target
 write(R/'checks/returns.json',dict(fully_sealed=True,counts=dict(k),seats=len(registry),returns=hfile(R/'logs/review-returns.jsonl'),code=hfile(Path(__file__))))
