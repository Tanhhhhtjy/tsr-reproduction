"""Check label sensitivity and recover chronology without relying on the first algorithm's case names."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from verify import generate
data=get('checks/linked.json');z=get('checks/recovered.json');verdicts=get('checks/sensitivity-rows.json')
a=get('checks/sensitivity.json');hits=defaultdict(Counter)
ref={str(v['i']):v for v in old('bridge','checks/cross-rows.json') if str(v['i']) in data}
deps['synthesis-20261216']='f849db09156be189dd2e2f26b3b46a09ebb860503abb660ac5b69f8da7d2fd8b'
delta=old('synthesis','checks/bridge-rows.json')
st=Counter();rowsets={};special=Counter();rev=Counter()
for i,r in data.items():
 views=generate(r);d=z[i];state=verdicts[i];t=ref[i];candidates=set(r['d'])
 for experiment,opts in views.items():
  maybe={x+'>'+y for x in candidates-set(d['N'])for y in candidates-set(d['Y']) if x!=y}
  actual=opts&maybe
  for k,p in [('u_single',actual),('u_observed',actual&set(d['wins'])),('u_upper',actual&set(d['wins'])| (actual-set(d['measured'])))]:
   assert bool(p)==(experiment in state[k])
   hits[experiment][k]+=int(bool(p))
 source_changes=[]
 for step in ['D1','D2']:
  m=t[step];o=t[step+'_no_past']
  source_changes.append('added' if 'R'not in o else 'same'if o['R']==m['R']else 'replace_R')
 assert source_changes[0]==source_changes[1]==state['policy']
 win=lambda pos,neg:pos in d['Y']and neg in d['N']and pos+'>'+neg in d['wins']
 for key,sign in [('H','D1'),('B','D2')]:
  assert win('R',key)==state['fields'][sign+'_wrong']
  assert win(key,'R')==state['fields'][sign+'_right']
 if state['fields']['D1_wrong']:assert state['fields']['D1_wrong_positive_shift']==(delta[i]['margin']>0)
 if state['fields']['D1_right']:assert state['fields']['D1_good_positive_shift']==(delta[i]['margin']>0)
 if state['fields']['wrong_either']:
  st['wrong']+=1;st['replace_R']+=state['policy']=='replace_R';st['also_peer']+=state['fields']['other_of_BH_usable_vs_loser']
  options=views['5_any']&{p+'>'+n for p in d['Y']for n in d['N']}
  ok=bool(options&set(d['wins']));eligible=bool(options-set(d['measured']))or ok
  st['known']+=ok;st['possible']+=eligible
  if state['fields']['wrong_both']:
   st['both']+=1;st['both_otherknown']+=ok;st['both_otherpossible']+=eligible
  key=('both' if win('R','H') and win('R','B') else 'H_only'if win('R','H') else 'B_only')
  rev[key]+=1
  if win('R','H') and win('R','B') and not eligible:
   st['no_other_max']+=not any(x!='R' and r['d'][x]['s']==5 for x in d['Y'])
   st['no_other_any']+=d['Y']==['R']
   st['wrong_both_R_strict_only']+=int(not any(x!='R'for x in d['Y']))
 assert all(r['d'][x]['L']<=2500 for x in d['Y'])
 if len(d['Y'])==0 and set(d['N'])==candidates:special['all_N']+=1
 if d['Y']==['R']:special['only_R']+=1
 if d['Y'] and not d['N']:special['n_without_N']+=1
 if not d['Y']:special['n_without_Y']+=1
assert dict(hits)==a['u_sensitivity']
for name,b in a['program_by_origin'].items():
 u=[y['fields'] for y in verdicts.values()if name=='all' or y['policy']==name or (name=='clean' and y['overlap_removed'])]
 assert len(u)==b['n'] and all(sum(e[k]for e in u)==v for k,v in b.items() if k!='n')
result=dict(verified=True,changed_D1_D2_confirmed=True,conditions=len(hits),reverse_bounds=st,reverse_groups=rev,absolute=special,pins=records)
save('checks/sensitivity-audit.json',result)
print(st,rev,special)
