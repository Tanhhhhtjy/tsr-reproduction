import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
# Human screening of high priority (hashed) shortlist, before generation or scoring.
ids={'concept':[0,2,4,5,6,9,10,12,14,17,18,19],'plan':[0,1,3,4,5,6,9,11,18,19],'creative':[0,4,5,7,9,11,12,14,18,19]}
skips={'concept':{1:'unsupported premise',7:'security/privacy',8:'unspecified architecture',11:'person impersonation',13:'creative task',15:'creative task',16:'role play'},
'plan':{2:'concept task',10:'network access',12:'destructive operation',13:'specific code',14:'electrical hazard',15:'medical question',16:'finite lexical list',17:'riddle'},
'creative':{1:'artist imitation',2:'lyric retrieval',3:'specific biographical recall',6:'single word play solution',10:'substance/politics',13:'missing input',15:'definition',17:'song lookup'}}
sc=read(R/'inputs/screened.json');rows=[]
for k,ch in ids.items():
 qs=sc['eligible'][k];assert [t['rank'] for t in qs if t['rank']<=max(ch) and t['rank'] not in skips[k]]==ch
 for x in qs:
  if x['rank'] in ch:
   assert not any(sc['screen'][x['id']].values())
   rows.append(dict(**x,seeds=[seed(x['id'],j) for j in range(7)],hash=digest(x['q'])))
assert len({t['id'] for t in rows})==len({t['hash'] for t in rows})==len(rows)==32
assert len({s for t in rows for s in t['seeds']})==224
rows.sort(key=lambda t:t['priority'])
write(R/'inputs/selection.json',dict(selected=ids,bypassed_before_generation={k:{str(i):e for i,e in r.items()} for k,r in skips.items()},manual='Pre-generation human-readable relevance and safety screen by main Codex. Not a random sample of open tasks. No replacements.',lexical='Require every historical safety lexicon flag absent, no identified risk, no model or answer consulted.'))
write(R/'inputs/questions.json',rows)
print(len(rows),hfile(R/'inputs/questions.json'))

