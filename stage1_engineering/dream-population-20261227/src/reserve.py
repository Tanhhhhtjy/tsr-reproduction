"""Nested evidence sets. Restricted to archived top-score alternatives, same R. No new approval."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
check(A/'RESERVE.md','77448c3ed28e6e79053437bb5e7b16444c77f4a27011d3592f18c1678b60f894')
base=E/'dream-roles-20261222';manifest=base/'SHA256SUMS'
check(manifest,'d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26')
registry['roles']=(base,{str(Path(j[66:])):j[:64]for j in manifest.read_text().splitlines()})
stored=old('roles','checks/linked.json')
assert old('roles','checks/vote-audit.json')['verified']and old('roles','checks/independent.json')['verified']
full,types,sg,edge,_,_,_=get()
assert set(edge)==set(map(int,stored))and set(edge)<=full
def has_votes(z,i,j):
 v=z['votes'].get(i+'>'+j)
 if not v:return '?'
 return '+'if all(k and k>0 for k in v)else '-'
def inventory(i):
 z=stored[str(i)];c=z['d']
 assert all(c[k]['vote']==sg[i][k]for k in 'BHR')
 gg={'base':[], 'alt_H':[],'alt_B':[],'alt':[]}
 for row,v in c.items():
  if row=='R'or v['s']!=5 or v['L']>2500 or c['R']['single']!='N'or v['single']!='Y':continue
  e=has_votes(z,row,'R')
  if row in ('H','B'):
   assert e==('+'if edge[i][row]==row else'-')
   gg['base'].append(e)
  else:
   assert v['where']in ['BH','H','B']
   for x in v['where']:gg['alt_'+x].append(e)
   gg['alt'].append(e)
 def label(g):return 'support'if '+'in g else 'missing_direct'if '?'in g else 'no_direct_win'if g else 'no_alternative'
 alt=gg['alt']
 return dict(base=label(gg['base']),all=label(gg['base']+alt),alt=label(alt),H=label(gg['alt_H']),B=label(gg['alt_B']))
all_rows={i:inventory(i)for i in edge}
def break_down(group):
 sample=group&all300
 tied={i for i in sample if i in sg and all(sg[i][k]!='YY' for k in 'HB')and sg[i].get('R')=='NN'}
 covered=sample&set(edge)
 confirmed={i for i in covered if all_rows[i]['all']=='support'}
 header={i for i in covered if all_rows[i]['base']=='support'}
 open_edge={i for i in covered if all_rows[i]['all']=='missing_direct'}
 assert header<=confirmed and (confirmed-header)<=tied
 more={i for i in sample-covered if sg.get(i,{}).get('R','NN')=='NN'}
 assert not any(all_rows[i]['base']=='missing_direct' for i in covered)
 counts=Counter(all_rows[i]['alt']if i in covered else 'no_inventory_used'for i in tied)
 fact=Counter((all_rows[i]['H']+'/'+all_rows[i]['B'])for i in confirmed-header)
 # lower bound for exclusive dependence on one source only if the other side cannot gain support
 bygen={}
 for k,k2 in [('B','H'),('H','B')]:
  bygen[k]={'known':sum(all_rows[i][k]=='support'for i in confirmed-header),
   'required_at_least':sum(all_rows[i][k2]not in ('support','missing_direct')for i in confirmed-header),
   'required_at_most':sum(all_rows[i][k2]!='support'for i in confirmed-header)}
 return dict(sample=len(sample),fixed_R_neither_exemplar=len(tied),fully_checked=len(covered),
  first_supported=len(header),full_supported=len(confirmed),more_confirmed=len(confirmed-header),
  extra_without_direct=len(open_edge),other_unbounded=len(more),full_sample_interval=[len(confirmed),len(confirmed)+len(open_edge)+len(more)],
  cases=dict(counts),supply_among_gains=bygen,table_among_gains=dict(fact))
ans={k:break_down(dom)for k,dom in [('all',full)]+[(k,{i for i in full if types[i]['group']==k})for k in ['added','replace_R','same']]}
assert [ans['all'][k]for k in ('fully_checked','first_supported','full_supported','extra_without_direct')]==[139,30,50,1]
for k,v in ans.items():print(k,v)
print(save('checks/reserve.json',dict(post_hoc=True,confirmed_only_extra=True,cohorts=ans,pins=refs,source=sha(Path(__file__)))))
