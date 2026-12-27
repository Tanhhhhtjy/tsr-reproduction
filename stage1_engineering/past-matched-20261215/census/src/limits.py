"""After seeing the primary outcome. Keep all edges unchanged. No reassignment of actual data."""
from pathlib import Path
import json,hashlib,collections
C=Path(__file__).resolve().parents[1]
def load(f):return json.loads((C/f).read_bytes())
data=load('rows.json')
def bound(cap):
 tally=collections.Counter();source=collections.Counter();ids={}
 for k,r in data.items():
  if r['risk']:continue
  items=[x for x in r['items'].values() if not cap or max(x['length'],x['L'])<=2500]
  if not items:continue
  win=any(x['label'].startswith('chosen') for x in items)
  lose=any(x['label'].startswith('other') for x in items)
  small=[x for x in items if x['label']=='chosen_slight']
  flipped=[x for x in items if x['label']=='other_slight']
  best=min(items,key=lambda x:(abs(x['delta']),x['first']))
  tally['available']+=1
  tally['one_fixed_edge_right']+=best['label']=='chosen_slight'
  tally['one_edge_if_orientation_known']+=best['label'] in ('chosen_slight','other_slight')
  tally['held_positive']+=bool(small)
  tally['allow_orientation']+=bool(small or flipped)
  tally['only_positive']+=bool(small and not flipped)
  tally['both']+=bool(small and flipped)
  tally['only_other']+=bool(flipped and not small)
  tally['no_slight']+=not (small or flipped)
  tally['no_positive_any_strength']+=not win
  tally['any_clear_or_slight_either']+=win or lose
  if flipped and not small:
   gaps=[x['gap'] for x in flipped]
   status='recognised' if any(g is not None and g<0 for g in gaps) else 'tie_available' if 0 in gaps else 'missing' if all(g==None for g in gaps) else 'only_positive_or_missing'
   source[status]+=1
  ids[k]=[int(bool(small)),int(bool(flipped))]
 ref=load('results.json')['cap' if cap else 'all']
 assert tally['held_positive']==ref['coverage']['any_slight']
 assert tally['one_fixed_edge_right']==ref['rules']['nearest']['primary']
 raw=collections.defaultdict(set)
 for k,r in data.items():
  if not r['risk']:
   for x in r['items'].values():
    if cap and max(x['length'],x['L'])>2500:continue
    a,b=x['left'],x['right']
    if a==b==1:raw['fixed'].add(k)
    if a==b==-1:raw['backwards'].add(k)
 assert len(raw['fixed']|raw['backwards'])==tally['allow_orientation']
 assert len(raw['backwards']-raw['fixed'])==tally['only_other']
 return dict(count=tally,existing_judge_on_new_cases=source,flags=ids)
out=dict(scope='Post hoc same comparisons. Upper bound only, not a model policy or an absolute quality label. Slight only on two independent votes. Do not reuse blind votes for training.',all=bound(False),cap=bound(True),source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
f=C/'checks/orientation.json'
if f.exists():assert load(f)==out
else:f.write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
for k in ['all','cap']:print(k,out[k]['count'],out[k]['existing_judge_on_new_cases'])

