"""Descriptive accounting, fixed before joining streams. Not an additional pass rule."""
from pathlib import Path
import sys,itertools,random,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def network():
 slots=read(R/'run/details.json')
 table={(v['id'],v['arm'],v['slot']):v for v in slots}
 assert len(table)==len(slots)==672
 topics=read(R/'inputs/questions.json')
 out={}
 for b in ['base','reverse']:
  flow=collections.Counter();cross=collections.Counter()
  for q in topics:
   for slot in range(7):
    u,v=[table[q['id'],a,slot] for a in ['forward',b]]
    cross[(u['grade']+v['grade'])]+=1
    if u['eligible'] and v['eligible']:
     flow['both']+=1
     flow['plus_on_both']+=u['grade']=='Y';flow['comparator_on_both']+=v['grade']=='Y'
     flow['gain_same_availability']+=u['grade']=='Y' and v['grade']!='Y'
     flow['loss_same_availability']+=v['grade']=='Y' and u['grade']!='Y'
     flow['strict_N_to_Y']+=v['grade']=='N' and u['grade']=='Y'
     flow['strict_Y_to_N']+=v['grade']=='Y' and u['grade']=='N'
    elif u['eligible']:
     flow['forward_only']+=1;flow['forward_only_good']+=u['grade']=='Y'
    elif v['eligible']:
     flow['comparator_only']+=1;flow['comparator_only_good']+=v['grade']=='Y'
    else:flow['neither']+=1
  assert flow['both']+flow['forward_only']+flow['comparator_only']+flow['neither']==224
  f=flow['plus_on_both']-flow['comparator_on_both']
  assert f==flow['gain_same_availability']-flow['loss_same_availability']
  e=flow['forward_only_good']-flow['comparator_only_good']
  assert f+e==read(R/'run/measurement.json')['versus'][b]['good']['raw']
  out[b]=dict(counts=dict(flow),on_both_eligible=f,one_side_ineligible=e,total=f+e,joint=dict(cross))
 return out
if __name__=='__main__':
 z=network();print(z)
 write(R/'checks/availability.json',dict(comparisons=z,method='post-protocol descriptive identity on same question and random seed, using both-approved vs all other response outcomes. No causal interpretation, especially conditioning on post-generation eligibility. First grade is forward. Dash refers to an ineligible slot.'))

