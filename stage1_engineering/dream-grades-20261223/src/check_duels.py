"""Cross-check strict attainable intervals by direct ordered duels & tournament events."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
report=get('checks/paired.json')
for file,hash_ in report['used'].items():check(P/file,hash_)
groups['role']=(E/'dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26')
d=old('role','checks/linked.json')
legacy=ties('checks/match-rows')
score={a['i']:a for a in ties('checks/scored-rows') if a['role']=='old'}
elig={a['i']for a in legacy}
assert len(elig)==137
events=get('checks/events.json')
origin=load_strengths()
of={};dominates=defaultdict(set)
for j,row in enumerate(events['comparisons']):
 i=row['root']
 if i not in elig:continue
 names=sorted(origin[i]['rows']);a,b=(names[row[s]]for s in ['i','j'])
 of[i,a,b]=j,1;of[i,b,a]=j,-1
 if row['thresholds']==[[1,0]]*4:dominates[i].add(b)
 if row['thresholds']==[[-1,0]]*4:dominates[i].add(a)
start=[r['near_infinity_T']for r in events['comparisons']]
states=[start]
for c in events['cuts']:
 state=states[-1];end=state.copy();middle=state.copy()
 for k in c['pairs']:end[k]=-state[k];middle[k]=0
 states.extend([middle,end])
states.append(get('checks/legacy-order.json'))
allstates=[Counter()for _ in states];counts=Counter()
for i in sorted(elig):
 x=d[i];v=score[i];assert x['d']['R']['single']==v['R']
 back={key:a for a,key in x['ids'].items()}
 opts=[back[key]for key in v['key']]
 assert [x['d'][y]['single']for y in opts]==v['g']
 seen={y for y in opts if y+'>R'in x['votes']}
 counts['raw_duels']+=len(seen)
 if v['R']!='N' or v['Y']==0:continue
 good={k for k in opts if x['d'][k]['vote']=='YY'}
 sure={k for k in good&seen if all(y in (-1,-2)for y in x['votes']['R>'+k])}
 possible=sure|(good-seen)
 counts['available']+=1;counts['confirmed']+=bool(sure);counts['loose']+=bool(possible);counts['orig']+=opts[0]in sure
 reachable=set()
 for n,std in enumerate(states):
  if i not in origin:
   pool=set(opts)
  else:
   prior=opts[0]
   for alt in opts[1:]:
    t,u=of[i,x['ids'][prior],x['ids'][alt]]
    if std[t]*u<0:prior=alt
   pool={prior}
  if n==len(states)-1 and i in origin:assert pool=={opts[v['pick']]}
  if n<len(states)-1:reachable.update(pool)
  allstates[n].update(dict(Y=bool(pool&good),sure=pool<=sure,possible=bool(pool&possible)))
 if sure and not sure&reachable:counts['certain_selection_out_of_reach']+=1
 if good&reachable:continue
 counts['unreachable']+=1;counts['lost_original']+=opts[0]in sure
 counts['lost_strict']+=bool(sure)
 counts['lost_by_dom']+=bool(sure) and not any(x['ids'][y]not in dominates[i]for y in good)
def row(xx):return [xx[y]for y in ['Y','sure','possible']]
p=report['results'];o=p['overall'];j=p['subsets']
assert row(allstates.pop())==p['prior_t1']
assert [list(y) for y in sorted(set(tuple(row(c)) for c in allstates))]==p['all_joint_totals']
assert counts==dict(raw_duels=o['checked_exact_draft_duels'],available=o['one_single_qualifies'],confirmed=o['one_known'],loose=o['one_possible'],orig=o['H_won'],
    certain_selection_out_of_reach=o['known_but_never_selectable'],unreachable=p['reach']['miss'],lost_original=j['miss_earliest_good'],lost_strict=j['miss_yes'],lost_by_dom=j['dominated_yes'])
record('checks/duels-audit.json',dict(verified=True,checks=counts,used=used,bound=sha(R/'checks/paired.json'),source=sha(Path(__file__)),states=len(allstates)))
print('checked',counts,len(allstates))
