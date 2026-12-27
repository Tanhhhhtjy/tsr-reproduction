from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from factor import *
record(G/'SLOT.md','4cae337f6b941aa3683278b95b6be8ad4111298099ba8021682d1aea0e63dd92')
table=dct(record(R/'checks/layout.json',pin_layout))['roots']
label=past('fresh','run/votes')
items=[]
def level(q,j):
 k=q['slots'][j]
 if k not in q['legal']:return 'x'
 if k not in label:return '?'
 return str(int(label[k]==['Y','Y']))
for s,t in table.items():
 a=t['worlds']['HH'];b=t['worlds']['TT']
 for j,same in enumerate(t['same']):
  items.append((s,j,same,level(a,j),level(b,j),a['slots'][j]==a['pick']and b['slots'][j]==b['pick']))
def stats(v):
 tab=Counter(a+b for _,j,_,a,b,_ in v)
 pre={'n':len(v),'cross':tab,'roots':len(set(x[0]for x in v)),
      'all_picked_slot':dict(Counter(str(j)for _,j,_,_,_,p in v if p))}
 for i,w in enumerate(['lower','upper']):
  hits=Counter()
  for _,_,_,a,b,_ in v:
   x,y=int(a=='1'or (not i and a=='?')),int(b=='1'or(i and b=='?'))
   hits.update({'H':x,'T':y,'delta':y-x,'gain':int(y>x),'loss':int(y<x)})
  pre[w]=dict(hits)
 return pre
out={k:{str(w):stats([r for r in items if (all_slots or r[1]==0)and r[2]==w])for w in [0,1]}for k,all_slots in [('first',0),('all',1)]}
assert sum(out['first'][k]['n']for k in '01')==459 and out['all']['1']['n']==1729
print(write('checks/slot.json',dict(source=sha(Path(__file__)),by=out,inputs=pins)))
for k,z in out.items():
 for j,v in z.items():print(k,j,v['n'],v['all_picked_slot'],v['lower'],v['upper'],dict(v['cross']))
