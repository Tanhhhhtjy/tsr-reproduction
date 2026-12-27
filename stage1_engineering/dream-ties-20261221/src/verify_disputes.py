"""Direct inequalities for the two-seat endpoints using the previously checked prefix switches."""
import os,json,math,sys,hashlib
from pathlib import Path
from fractions import Fraction
R=Path(__file__).resolve().parents[1]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def g(p):return json.loads(p.read_bytes())
F=R.parent/'dream-fresh-20261216'
checks=R/'checks'
d=g(checks/'disputes.json')
assert h(checks/'dispute-rows.json')==d['rows']
s=g(checks/'reserve-rows.json');assert h(checks/'reserve-rows.json')==d['archive']
for path,pin in d['pins'].items():assert h(R.parent.parent/path)==pin
orders=g(F/'run/order.json')
ratings=g(F/'run/votes.json')
assert len(s)==459
result={}
for k,v in d['endpoints'].items():
 t=[r for r in s if k=='all' or r['all5']]
 assert all((r['keys']['later'] is None or r['keys']['later'] not in set(orders[r['root']]['h']['order'])) for r in t)
 def fit(x):return x=='Y'
 def may(x):return x in ('Y','U')
 def amber(r):
  return all(ratings.get(kk)==['N','N'] for kk in orders[r['root']]['h']['order'])
 def certain(r):
  return r['got_at']>0
 def count(cond):
  return sum(1 for r in t if cond(r))
 l0=count(lambda r:r['default']=='N' and not may(r['alt']) and fit(r['next']))
 l1=count(lambda r:not fit(r['default']) and not fit(r['alt']) and may(r['next']))
 h0=count(lambda r:r['default']=='N' and not may(r['next']) and fit(r['alt']))
 h1=count(lambda r:not fit(r['default']) and not fit(r['next']) and may(r['alt']))
 assert not any(may(r['next']) or may(r['alt']) for r in t if r['default']=='-')
 # As a difference, minima/maxima on the two events oppose and are attained by the same assignment.
 delta=[l0-h1,l1-h0]
 ranges=dict(later_alone=[l0,l1],same_alone=[h0,h1],delta=delta,
  total_extra=[count(lambda r:fit(r['next']) and not may(r['default'])),count(lambda r:may(r['next']) and not fit(r['default']))],
  extra_supply=[count(lambda r:fit(r['next']) and amber(r)),count(lambda r:may(r['next']) and not certain(r))],
  also_found=[count(lambda r:fit(r['next']) and not may(r['default']) and certain(r)),count(lambda r:may(r['next']) and not fit(r['default']) and not amber(r))])
 # When h was uncertain, any other potential successful answer must be distinct from it.
 def any_other_may(r):
  return any(ratings[u]!=['N','N'] for u in orders[r['root']]['h']['order'][1:] if u in ratings)
 ranges['also_found'][1]=count(lambda r:may(r['next']) and not fit(r['default']) and any_other_may(r))
 for metric,b in ranges.items():assert b==[v['endpoints'][metric][a] for a in ('low','high')],(k,metric,b)
 assert delta[0]<=-1 and v['endpoints']['delta']['strict']==v['min_to_erase']==v['min_to_reverse']-1
 # An individual U flip cannot change the difference by more than one, since each key belongs to one slot.
 definite=ranges['also_found'][0];extra=ranges['extra_supply'][1]
 # A constructive completion attains both extremes of the fraction jointly.
 # If an extra Y is already established, turn off additional recoveries, retain necessary ones.
 # Otherwise keep all current options failing, and turn on a possible later winner.
 fixed_min=fixed_max=0
 for r in t:
  if certain(r):
   used_first=may(r['default']);chosen_later=fit(r['next'])
   fixed_min+=int(chosen_later and not used_first)
  else:
   assert not fit(r['default'])
   fixed_max+=int(may(r['next']))
 assert (fixed_min,fixed_max)==(definite,extra)
 result[k]=dict(ranges=ranges,guaranteed_represented_share=str(Fraction(definite,definite+extra)),minimum_U_to_flip=v['min_to_reverse'])
out=dict(pass_all=True,source=h(checks/'disputes.json'),script=h(Path(__file__)),verify=result)
p=checks/'disputes-independent.json'
if not p.exists():p.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
assert g(p)==out
print(result)

