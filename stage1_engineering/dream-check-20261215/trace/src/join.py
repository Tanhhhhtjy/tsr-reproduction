from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from common_d import *
tr=R/'trace';doc=read(tr/'protocol.json')
assert all(hfile(R/p)==sha for p,sha in doc['pins'].items())
vmap=read(tr/'private/map.json');seen=collections.defaultdict(list)
receipts=dict(l.split() for l in (tr/'logs/returns.txt').read_text().splitlines() if l.strip())
assert set(receipts)==set(vmap)
for panel in doc['panels']:
 all_seen=set()
 for n in panel:
  d=tr/'review'/n;q=read(d/'receipt.json');v=read(d/'votes.json');lit=read(d/'packet.json')
  assert len(lit)==len(v)==q['n']==38 and q['complete'] and q['utc']>=doc['utc']
  assert hfile(d/'packet.json')==doc['packets'][n]['sha256']==q['packet']
  assert hfile(d/'votes.json')==hfile(d/'progress.json')==q['votes']==receipts[n]
  for item in lit:
   i,a,first=vmap[n][item['id']]
   assert i+a not in all_seen;all_seen.add(i+a)
   cat=v[item['id']][0]
   if len(cat)==3:
    cat=cat[0]+cat[1+first]+cat[2-first]
   seen[i+a].append(cat)
 assert len(all_seen)==76
assert len(seen)==76 and all(len(v)==2 for v in seen.values())
r=read(R/'rows.json')
def compound(v):
 c1,c2=v
 if c1[0]!=c2[0] or c1[0] not in ['T','W']:return '-??'
 return c1[0]+''.join(x if x==y else '?' for x,y in zip(c1[1:],c2[1:]))
withdraw={j[:-1] for j,w in seen.items() if 'S' in w}
rows={}
for j,v in seen.items():
 i,a=j[:-1],j[-1];x=r[i][a]
 if i in withdraw:continue
 assert not r[i]['archive_good']
 status=x['check'][0] if x['check'] in ['TT','WW'] else 'other'
 y=compound(v);c=bool(y[0]==status)
 rows[j]=dict(first_check=x['check'],arm=a,prior=status,conclusive=c,four_rater=y if c else None,blind=v,agreed=y,matched=r[i]['same_input'],answer_ok=x['supplement']['approved'])
write(tr/'rows.json',rows)
def agg(fr):
 g=dict(n=len(fr),confirmed=sum(k['conclusive'] for k in fr),sides=collections.Counter(k['four_rater'][1:] for k in fr if k['conclusive']),test_not_reconfirmed=sum(not k['conclusive'] for k in fr))
 for label,flag in [('present','1'),('absent','0'),('unclear','?')]:
  chosen=[k for k in fr if k['conclusive'] and k['four_rater'][2]==flag]
  g[label]=len(chosen);g[label+'_and_final_pass']=sum(k['answer_ok'] for k in chosen)
  g[label+'_and_final_not_pass']=len(chosen)-g[label+'_and_final_pass']
 return g
stats={}
for kind in ['T','W']:
 for group,t in [('both',True),('Q',False),('H',False)]:
  subset=[d for d in rows.values() if d['prior']==kind and (t or d['arm']==group)]
  stats[kind+group]=dict(all=agg(subset),empty_control=agg([d for d in subset if d['matched']]))
  print(kind,group,stats[kind+group])
out=dict(votes=152,excluded=sorted(withdraw),tables=stats,source=hfile(tr/'rows.json'),protocol=hfile(tr/'protocol.json'),script=hfile(Path(__file__)),original_summary=hfile(R/'summary.json'),units='issue per prompt per arm, repeated prompts across arms; descriptive only',code='T: 1 problem persists. W: 1 answer embodies bad premise. First digit is archived control, second digit is visible note. ? is split/unclear.')
write(tr/'summary.json',out)
