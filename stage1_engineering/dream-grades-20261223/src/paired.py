"""Read already-verified opposing-order comparisons two ways. No proxy labels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
for path,h in [('checks/recount.json','fa3f150971715cba39d8307c411648e724758906654e950937ffdf583e582a29'),('checks/limits.json','5fc4db4c4f8feea9699a3dbd64066af4b712407283778a72bc2fe8c7338fef51')]:check(R/path,h)
check(A/'PAIR.md','3f97422430f005dd5dc491dfbc3cd8cd450fe9cf7f2bc990f68fec475916957e')
groups['role']=(E/'dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26')
recovered=old('role','checks/recovered.json')
receipts=old('role','checks/vote-audit.json')
assert receipts['verified'] and receipts['vote_entries']==4710
check(groups['role'][0]/'checks/recovered.json',receipts['derived_hash'])
links=old('role','checks/linked.json')
direct=ties('checks/bounds-independent')['direct_by_id']
votes=[g for g in ties('checks/vote-rows') if g['role']=='old' and g['R'] is not None]
assert len(votes)==137 and set(direct)==set(g['i']for g in votes)
ev=get('checks/events.json');check(R/'checks/events.json',get('checks/isolated.json')['events'])
tab=load_strengths();events=ev['cuts'];arr=ev['comparisons']
legacy=get('checks/legacy-order.json')
L=2*len(events)+1;idx={}
for j,x in enumerate(arr):
 i=x['root'];keys=sorted(tab[i]['rows'])
 if tab[i]['tag']!='old':continue
 a=keys[x['i']];b=keys[x['j']]
 idx[i,a,b]=(j,1);idx[i,b,a]=(j,-1)
def decisions(g):
 i=g['i'];k=g['key'];n=len(k)
 if i not in tab:
  assert len(set(g['g']))==1
  return [set(k)]*(L+1),set()
 result=[set()for _ in range(L+1)];ruled=set()
 for a in k:
  active=set(range(L+1))
  for b in k:
   if a==b:continue
   e,s=idx[i,a,b];h=arr[e]
   if s*h['dominator']<0:ruled.add(a)
   y=s*h['near_infinity_T'];u=0
   for j in h['points']:
    if y<0:active.difference_update(range(u,2*j+1))
    if k.index(b)<k.index(a):active.discard(2*j+1)
    u=2*j+2;y=-y
   if y<0 or (not y and k.index(b)<k.index(a)):active.difference_update(range(u,L))
   if s*legacy[e]<0 or (not legacy[e]and k.index(b)<k.index(a)):active.discard(L)
  for state in active:result[state].add(a)
 assert all(len(r)==1 for r in result)and not ruled&set.union(*result)
 return result,ruled
overall=Counter();trans=Counter();counts=Counter();source=[]
for g in votes:
 i=g['i'];r=recovered[i];f={v:k for k,v in links[i]['ids'].items()}
 assert g['R']==('N'if 'R'in r['N']else 'Y' if 'R'in r['Y']else 'U')
 assert set(g['key'])<=set(f)
 ys={k for k,y in zip(g['key'],g['g'])if y=='Y'}
 assert ys=={k for k in g['key']if f[k]in r['Y']}
 known={k for k in g['key']if f[k]+'>R'in r['measured']}
 won={k for k in g['key']if f[k]+'>R'in r['wins']}
 assert known==set(direct[i])
 assert won=={k for k,x in direct[i].items()if x['outcome']=='over'}
 overall['checked_exact_draft_duels']+=len(known)
 if g['R']!='N' or not ys:continue
 options,dom=decisions(g);reachable=set.union(*options[:L]);orig=g['key'][0]
 gains=ys&won;may=gains|(ys-known)
 cell='miss'if not (ys&reachable)else 'hit'
 strict=(ys<=dom)
 counts[cell]+=1
 tri='yes' if gains else 'possible' if may else 'no'
 trans[cell+'_'+tri]+=1
 if strict:
  assert cell=='miss'
  trans['dominated_'+tri]+=1
 if orig in gains:
  overall['H_won']+=1;trans[cell+'_earliest_good']+=1
 overall['one_single_qualifies']+=1
 overall['one_known']+=bool(gains)
 overall['one_possible']+=bool(may)
 overall['known_but_never_selectable']+=int(bool(gains) and not bool(gains&reachable))
 overall['R_both_ends']+=int(orig in ys)
 if g['i']not in tab:overall['good_but_selection_unmeasured']+=1
 source.append([(int(bool(v&ys)),int(v<=gains),int(bool(v&may)))for v in options])
assert counts==dict(hit=26,miss=20)
assert overall['R_both_ends']==overall['H_won']==24 and sum(trans['dominated_'+k]for k in ('yes','possible','no'))==13
totals=[tuple(sum(v)for v in zip(*xs))for xs in zip(*source)]
legacy_totals=totals.pop()
assert legacy_totals==(24,7,24) and legacy_totals in totals
assert {t[0] for t in totals}<={*range(20,27)}
assert (min(t[0]for t in totals),max(t[0]for t in totals))==(20,26)
assert all(a>=c>=b for a,b,c in totals)
ans=dict(overall=overall,reach=counts,subsets=trans,prior_t1=legacy_totals,columns=['endpoints','supported_min','possible_max'],
         all_joint_totals=sorted(set(totals)),minima=[min(t)for t in zip(*totals)],maxima=[max(t)for t in zip(*totals)])
print(overview:={k:v for k,v in ans.items()if k!='all_joint_totals'})
record('checks/paired.json',dict(verified=True,used=used,results=ans,source=sha(Path(__file__))))
