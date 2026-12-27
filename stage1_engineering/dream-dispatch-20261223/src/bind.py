"""Freeze every decision before joining quality votes. Identifiers and metadata only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from dispatch import *
plan();p=grid()
a=old('slots','checks/binding.json')
assert a['matched_seed_input_bytes']and a['draws']==3213 and a['all_stopped']
assert fresh('checks/safety')['complete']
raw=fresh('run/slots');scores=fresh('run/scores')
risk=set(fresh('checks/ballots')['all_risk']);reference=fresh('run/order')
topics={v['root']for v in raw}-risk
assert topics==set(reference)-risk and len(risk)==21 and len(topics)==459
by={(v['root'],v['arm'],v['slot']):v for v in raw if v['root']in topics}
lookup={v['key']:v for v in scores if v['root']in topics}
assert len(by)==6426 and len(lookup)==5592
keys=set();allrows={};unique=set()
for i in sorted(topics):
 deck=[]
 for a in 'bh':
  for s in range(7):
   e=by[i,a,s];assert e['tokens']>0 and e['end']=='stop'
   eligible=e['excluded'] is None;u=lookup.get(e['key'])
   assert eligible==(u is not None)
   if eligible:
    assert (u['arm'],u['root'],u['slot'])==('j',i,None) and u['key']==e['key']
    assert 0<=u['score']<=5 and u['tokens']>0 and not u['error']
    assert e['key']not in keys;keys.add(e['key'])
    assert (i,e['sha'])not in unique;unique.add((i,e['sha']))
   deck.append(dict(id=e['key']if eligible else None,digest=e['sha']if eligible else None,s=u['score'] if u else None,w=e['tokens'],v=u['tokens']if u else 0))
 for a,m in [('h',7),('b',0)]:
  idx=choose(deck,range(m,m+7))
  assert (deck[idx]['id'] if idx>=0 else None)==reference[i][a]['first']
  assert idx==-1 or deck[idx]['s']==5
 allrows[i]=dict(deck=deck,**row(deck,p))
assert keys==set(lookup)
sig=save('checks/choices.json',dict(allocations=list(p),positions=p,rows=allrows))
h=record('checks/lock.json',dict(loaded=used,rows=len(allrows),legal=len(keys),issued=len(by),allocated=192,hash=sig,tests=sha(R/'checks/tests.json'),src={f.name:sha(f)for f in (R/'src').glob('*.py')}))
print('locked',h,sig)
