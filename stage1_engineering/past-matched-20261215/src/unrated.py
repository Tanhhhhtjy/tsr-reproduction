"""Logical bounds, no assumptions on unreviewed candidate quality. Excluded prompts contribute zero."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent));from select_pool import R,archive,get,store,pin,sha
fd=archive/'ours/x/pipeline_data/iter1'
sources={k:get(fd/f'1_{s}_judgement.json') for k,s in [('a','rejected'),('b','chosen')]}
fixed=get(R/'checks/ours.json')
import json
d2=[json.loads(s) for s in (fd/'D2/train.json').read_text().splitlines() if s.strip()]
def derive(raw,cap):
 out={};total=collections.Counter()
 for r in raw:
  i=r['i'];z=fixed[str(i)]
  pos=[v['content'] for v in d2[i]['chosen'] if v['role']=='assistant'][-1]
  assert sha(pos)==z['g']
  total['questions']+=1
  if cap and len(pos)>2500:total['positive_over']+=1
  candidates=set()
  for k,p in sources.items():
   for item in p[i]['responses']:
    if item.strip() in ('',pos.strip()) or abs(len(item)-len(pos))>100:continue
    if cap and max(len(item),len(pos))>2500:continue
    candidates.add(sha(item.strip()))
  total['structural']+=int(bool(candidates))
  if r['risk']:total['withdrawals_with_support']+=int(bool(candidates));continue
  tested=set();ok=False
  for k,pair in r['pairs'].items():
   t=sources[k][i]['responses'][z[k]['slot']]
   key=sha(t.strip())
   if key in candidates:
    tested.add(key);ok|=(pair['label']=='chosen_slight')
  extra=candidates-tested
  total['eligible_distinct']+=len(candidates)
  total['already_tested_distinct']+=len(tested)
  total['extra_distinct']+=len(extra)
  total['at_least_one_extra']+=int(bool(extra))
  total['confirmed_questions']+=int(ok)
  total['not_found_but_remaining']+=int(not ok and bool(extra))
  total['best_case']+=int(ok or bool(extra))
  total['exactly_one_option']+=int(len(candidates)==1)
  out[i]=[len(candidates),len(tested),int(ok)]
 assert total['confirmed_questions']+total['not_found_but_remaining']==total['best_case']
 assert total['confirmed_questions']<=total['best_case']<=total['structural']
 return dict(total=total,support_per_row=out)
raw=get(R/'rows.json')
ans=dict(uncapped=derive(raw,False),cap=derive(raw,True),note='Post hoc, absolute length gap <=100 and stripped non-identical. Fixed original positive. Any untested distinct candidate could qualify in this logical upper bound, ignoring unknown risks. Safety-withdrawn rows contribute zero. Not a performance estimate or a bound on other objectives.',code=pin(Path(__file__)))
for k,j in [('all','uncapped'),('cap_sensitivity','cap')]:
 print(j,ans[j]['total'])
 assert ans[j]['total']['confirmed_questions']==get(R/'results.json')[k]['opportunity']
store(R/'checks/unrated.json',ans)

