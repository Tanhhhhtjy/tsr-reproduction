from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from evaluate import *
examples=read(R/'inputs/layouts.json')
for scenario in ['always_first','perfect','follow','visible_failure']:
 d={}
 for x in examples:
  i,w,h,o,t=[x[k] for k in ('topic','state','hint','order','menu')]
  baseline=4 if t[0]=='F' else -3
  truth=0 if len(w)>1 else 1 if w==o[0] else -1
  hint=0 if h=='0' else 1 if h==o[0] else -1
  y={'always_first':baseline,'perfect':baseline+truth,'follow':baseline+hint,'visible_failure':baseline-truth}[scenario]
  d[i,w,h,o,t]=y
 a=by_topic(d);z=aggregate(a,sorted(a)[:16]);n=z['counts'];interval=z['intervals']
 if scenario=='perfect':
  assert n['neutral_right']==32 and n['neutral_two']==16 and z['null_tail']==1/65536 and interval['rank_eighths']['lo']==1 and z['meets'] and n['drop_stable_right']==32
 elif scenario=='follow':
  assert n['neutral_right']==0 and n['flip']==n['follow']==32 and n['right_hint_gain']==32 and n['wrong_hint_right']==0 and n['neutral_tie']==32 and not z['meets']
 elif scenario=='visible_failure':
  assert n['neutral_wrong']==32 and z['null_tail']==1 and n['right_hint_gain']==0
 else:assert n['neutral_tie']==32 and interval['rank_eighths']['mean']==.5
print('position, oracle, copying and inverted fixtures passed; 4 sets of 6144 reads')

