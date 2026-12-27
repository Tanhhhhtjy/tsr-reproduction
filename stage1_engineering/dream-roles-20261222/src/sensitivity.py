"""Robustness to unresolved single grades; join the two affected positive roles across a common negative."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from inventory import mark
pin(A/'SENSITIVITY.md','1b73eab486b3f09d6d84663d1e913225a3322fc7c2a57f987c594f714ab9285b')
deps['direction-20261221']='1200bc0554d5dcc205ccb868525679fa5e7cb2fefc6db50bec371838f2acc6c6'
deps['exposure-20261221']='d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9'
cohort=get('checks/linked.json');o=get('checks/recovered.json')
groups={str(a['i']):a for a in old('direction','checks/joined.json')}
seen={str(a['i']):a for a in old('exposure','checks/evidence-rows.json')}
roles={r['i']:r for r in get('checks/roles.json')}
tr={str(a['i']):a for a in old('bridge','checks/cross-rows.json')if str(a['i'])in cohort}
rows={}
for i,d in cohort.items():
 x=groups[i];t=seen[i];rr=roles[i];f=o[i];pieces=rr['role_detail']
 assert tr[i]['g']==x['case'] and x['source']==t['source']==rr['origin']
 assert all(d['d'][a]['vote']==x[a] for a in 'BHR')
 assert x['strict']==t['strict_reversed']==pieces['wrong_H']
 assert x['repeated']==pieces['wrong_both']
 assert x['strong_keep']==rr['policy']['H_R']['strict']
 assert x['dpos']==t['positive_shift_vs_R']
 def good(x,y):return x in f['Y'] and y in f['N'] and x+'>'+y in f['wins']
 a,b=good('H','R'),good('B','R')
 c,e=good('R','H'),good('R','B')
 assert [c,e]==[pieces['wrong_H'],pieces['wrong_B']]
 hit=set();may=set();YY=set()
 for l,r in itertools.permutations(d['d'],2):
  if l in f['N'] or r in f['Y']:continue
  winners=mark(d,l,r)
  YY|=winners
  if l+'>'+r in f['wins']:hit|=winners;may|=winners
  elif l+'>'+r not in f['measured']:may|=winners
 assert hit<=may<=YY
 fields={'D1_right':a,'D2_right':b,'right_either':a or b,'right_both':a and b,
    'D1_wrong':c,'D2_wrong':e,'wrong_either':c or e,'wrong_both':c and e,
    'first_only':c and not e,'second_only':e and not c,'D1_used':bool(t['step']>=0),
    'D1_wrong_positive_shift':c and x['dpos'],'wrong_both_positive_shift':c and e and x['dpos'],
    'D1_good_positive_shift':a and x['dpos'],'bad_R_use_other_top5':(c or e)and rr['policy']['5_any']['strict'],
    'other_of_BH_usable_vs_loser':(c or e) and rr['policy']['HB_peer']['strict']}
 assert not ((a or b) and (c or e))
 rows[i]=dict(policy=x['case'],fields=fields,old_R_len=rr['R_len'],overlap_removed=rr['clean'],
       u_observed=sorted(hit),u_upper=sorted(may),u_single=sorted(YY))
assert set(rows)==set(groups)==set(seen)
def pool(q):
 return dict(n=len(q),**{k:sum(r['fields'][k]for r in q)for k in fields})
counts={k:pool([r for r in rows.values() if k=='all'or r['policy']==k or k=='clean'and r['overlap_removed']]) for k in ('all','added','replace_R','same','clean')}
u={k:{j:sum(k in r[j]for r in rows.values())for j in ('u_observed','u_upper','u_single')} for k in edges()}
for k,t in u.items():
 z=get('summary.json')['all']['policies'][k]
 assert t['u_observed']>=z['confirmed']and t['u_upper']>=z['upper'] and t['u_single']>=z['both_single']
y=dict(inputs=records,u_sensitivity=u,program_by_origin=counts,rows_sha=save('checks/sensitivity-rows.json',rows))
save('checks/sensitivity.json',y)
for k,t in counts.items():print(k,[t[j]for j in ['n','right_either','wrong_either','wrong_both','D1_wrong','D2_wrong','D1_wrong_positive_shift','D1_good_positive_shift']])
print('unknowns',{k:u[k]for k in ('B_R','HB_R','trio','5_R','5_any','unrestricted')})
