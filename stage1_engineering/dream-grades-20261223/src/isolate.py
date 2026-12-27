import sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from poly import *
data=load_strengths()
rects=[]
matrix=[];group={};notes=Counter()
def key_of(p):
 return tuple((k,sgn(p[-1][1])*z)for k,z in p)
for t,(root,i,j,a,b) in enumerate(indexed(data)):
  grade_dom=[];x=[]
  for k in range(5):
   p=score(a,b,k)
   sign,r=roots(p)
   notes[str((k>0,sign,len(r)))]+=1
   if k==0:
    rec=dict(root=root,i=i,j=j,near_infinity_T=sign,points=[])
    for n,u in enumerate(r):
     # Record coincident polynomials as one event (including opposite orientations).
     key=(key_of(p),n)
     if key in group:
      group[key]['picks'].append(t)
     else:
      y=dict(p=p,arc=u,picks=[t])
      group[key]=y;rects.append(y)
   else:grade_dom.append(sign if not r else 0)
   x.append((sign,len(r)))
  rec['thresholds']=x[1:]
  rec['dominator']=grade_dom[0] if len(set(grade_dom))==1 else 0
  matrix.append(rec)
# Globally separate all non-identical critical points. Do not use grade tables.
for n in range(88):
 rects.sort(key=lambda x:x['arc'][0])
 conflict=set()
 for j in range(1,len(rects)):
  if rects[j-1]['arc'][1]>=rects[j]['arc'][0]:
   conflict.update([j-1,j])
 if not conflict:break
 for j in conflict:refine(rects[j]['p'],rects[j]['arc'])
 if n in (28,42,60,77):
  print('ties requiring algebraic identity check',n,len(conflict),flush=True)
else:raise ValueError('non-separated roots need exact common-root check')
for ib,row in enumerate(rects):
 for t in row['picks']:matrix[t]['points'].append(ib)
cuts=[dict(lower=str(r['arc'][0]),upper=str(r['arc'][1]),pairs=r['picks'])for r in rects]
h=save('checks/events.json',dict(cuts=cuts,comparisons=matrix))
print('events',len(cuts),'in',len(matrix),'refine',n,'root counts',dict(notes),flush=True)
record('checks/isolated.json',dict(events=h,inputs=used,shrink_rounds=n,counts=notes,unique_roots=len(cuts),
           files={k:sha(R/'src'/(k+'.py'))for k in ['isolate','poly','bind','base']}))

