"""Countercheck through the previously frozen policy tables and raw blinded votes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blindcodes import *
D=E/'dream-roles-20261222'
assert sig(D/'SHA256SUMS')=='d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26'
q=D/'checks/roles.json'
assert sig(q)=={str(Path(line[66:])):line[:64]for line in (D/'SHA256SUMS').read_text().splitlines()}['checks/roles.json']
raw=load(root/'checks/reserve.json')
tr,B,g,e,t,j,stats=rebuild()
rows={int(x['i']):x['policy'] for x in load(q)}
assert set(rows)==set(e)
def stat(x):
 for k,y in [('strict','support'),('possible','missing_direct'),('single','no_direct_win')]:
  if x[k]:return y
 return 'no_alternative'
for kind,v in raw['cohorts'].items():
 u={i for i in tr if kind=='all'or tr[i]==kind}&(set(t)|j)
 assert len(u)==v['sample']
 t0={i for i in u if g.get(i,{}).get('R')=='NN'and 'YY'not in (g[i]['H'],g[i]['B'])}
 z=u&set(rows)
 p={i for i in z if rows[i]['HB_R']['strict']};f={i for i in z if rows[i]['5_R']['strict']}
 assert p=={i for i in z if g[i].get('R')=='NN'and any(g[i][k]=='YY'and e[i][k]=='EE'for k in 'HB')}
 assert f-p=={i for i in t0&z if rows[i]['5_R']['strict']}
 out=sum(i not in g or g[i].get('R','NN')=='NN' for i in u-z)
 maxcount=sum(rows[i]['5_R']['possible']for i in z)
 assert v['full_sample_interval']==[len(f),maxcount+out]
 assert v['extra_without_direct']==maxcount-len(f) and v['other_unbounded']==out
 assert [len(t0),len(z),len(p),len(f),len(f-p)]==[v[m]for m in ['fixed_R_neither_exemplar','fully_checked','first_supported','full_supported','more_confirmed']]
 assert dict(Counter(stat(rows[i]['5_R']) if i in z else 'no_inventory_used'for i in t0))==v['cases']
 pairs=Counter('/'.join(stat(rows[i]['5_R_'+k])for k in 'HB')for i in f-p)
 assert dict(pairs)==v['table_among_gains']
 for k in 'HB':
  alt='B'if k=='H'else'H'
  n=sum(rows[i]['5_R_'+k]['strict']for i in f-p)
  mx=sum(not rows[i]['5_R_'+alt]['strict']for i in f-p)
  mn=sum(not rows[i]['5_R_'+alt]['possible']for i in f-p)
  assert v['supply_among_gains'][k]==dict(known=n,required_at_least=mn,required_at_most=mx)
print(write(root/'checks/independent-reserve.json',dict(policy_sha=sig(q),check=sig(root/'checks/reserve.json'),script=sig(Path(__file__)),families=4,verified=True)))
