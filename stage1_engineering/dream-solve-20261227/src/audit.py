"""Describe unparsed endings without credit or new inference. Track speed and resource changes separately."""
import sys,pathlib,re,collections
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
assert read('checks/independent.json')['verified']
allrows=read('raw/outputs.json')
q=source('private/controls.json');book=read('checks/decisions.json')
raw={row['uid']:row for row in allrows['rows']}
vocab=collections.Counter();missing=[];diff=collections.Counter();safety={}
for k,x in book.items():
 for j,v in enumerate(x['views']):
  text=raw[v['uid']]['text'].strip()
  target=q[k]['answers'][j];foil=q[k]['answers'][1-j]
  d=x['domain']
  diff[(d,'both' if v['win']and v['check']else 'solo' if v['win']else 'judge'if v['check']else 'neither')]+=1
  if d=='math':
   nums=re.findall('[0-9]+',text);numsQ=re.findall('[0-9]+',q[k]['questions'][j])
   vocab['other_candidate_shown']+=int(foil in nums);vocab['any_number_outside_problem_or_result']+=int(bool(set(nums)-set(numsQ)-{target}))
   vocab['only_sole_result_once_no_operands']+=int(nums==[target])
   vocab['only_sole_result_excluding_operands']+=int(set(nums)-set(numsQ)=={target})
   vocab['excess_repetition_of_result']+=int(nums.count(target)>1)
  if d=='rule':vocab['rule_first_line_only_gold']+=int(text.splitlines()[0].strip()==target)
  if v['choice']=='missing':
   missing.append(dict(key=k,version=j,uid=v['uid'],target=target,first_exact=text.splitlines()[0]==target,additional_lines=[l for l in text.splitlines()[1:]if l],score=0))
assert len(missing)==read('summary.json')['groups']['all']['missing']
rec=dict(qualifier='descriptive only, no relabeling',digits=dict(vocab),by_domain={d:{w:diff[(d,w)]for w in ['both','solo','judge','neither']}for d in ['math','rule']},unreadable=missing)
save('checks/ending-audit.json',rec)
print(rec['digits'],rec['by_domain'])
