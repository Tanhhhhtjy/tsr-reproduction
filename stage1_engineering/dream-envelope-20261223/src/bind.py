"""No vote files. Aggregate FP32 body probabilities only where no scalar is available yet."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
decision()
s=old('stability','checks/selection-seal.json');q=old('stability','checks/choices.json')
assert s['verified'] and old('stability','checks/exact.json')['verified']
assert s['sha']==sha(groups['stability'][0]/'checks/choices.json')
older=old('history','decisions.json')
a={}
for m in models:
 x=old('history','raw/'+m+'.json')
 assert x['arm']==m and s['inputs'][rel(D/'raw'/(m+'.json'))]==sha(D/'raw'/(m+'.json'))
 a[m]={y['id']:y for y in x['rows']}
res=[];cm=Counter()
for i,g in sorted(q.items(),key=lambda x:int(x[0])):
 if not g['clean']:continue
 keys=list(dict.fromkeys(g['views']['full']))
 assert keys[0]==g['B'] and g['H']in keys and len(keys)==len(g['values'])
 tab=[dict(answer=h,L=g['values'][h]['L'],n=g['values'][h]['n']+8,full_sum=[],full_mean=[],body_mean=[])for h in keys]
 for m in models:
  line=a[m][i]
  if m!='M1':
   name='raw/'+m+'/'+i+'.npz';p=asset('history',name)
   assert line['archive']==s['inputs'][rel(p)]==used[rel(p)]
   with np.load(p,allow_pickle=False)as b:raw=b['log'][:,2].astype(np.float64)
   cm['new_body_aggregates']+=len(keys)
  else:cm['reused_body']+=len(keys)
  j=0
  for h,z,t in zip(keys,tab,line['answers'],strict=True):
   n=t['n'];assert n==z['n']and t['answer']==h and n>8
   z['full_sum'].append(t['logp']);z['full_mean'].append(t['logp']/n)
   if m=='M1':
    hval=g['values'][h];b=hval['body']
    assert t['logp']/n==hval['more_likely']
   else:
    assert t['logp']==float(raw[j:j+n].sum())
    b=float(raw[j+5:j+n-3].sum()/(n-8))
   z['body_mean'].append(b)
   cm['reused_full']+=1;j+=n
  assert j==line['scored']
 scales={}
 for scale in units:
  den=max(float(v).as_integer_ratio()[1] for t in tab for v in t[scale])
  for t in tab:
   w=tuple(int(y*den)for y in t[scale])
   assert all(z/den==y for z,y in zip(w,t[scale]))
   t[scale]=w
  scales[scale]=den
  assert len({t[scale]for t in tab})==len(tab)
 row=dict(i=i,uncut=g['uncut'],items=tab,den=scales,controls={k:keys.index(h)for k,h in dict(B=g['B'],H=g['H'],short=g['sides']['full']['short'],M1_full=g['sides']['full']['more_likely'],M1_body=g['sides']['full']['body']).items()})
 for scale,k,sign in [('full_sum','history',(-1,1,0)),('full_sum','temporary',(0,-1,1)),('full_sum','reverse',(1,-1,0)),('full_mean','more_likely',(0,1,0)),('body_mean','body',(0,1,0))]:
  choose=max(range(len(keys)),key=lambda j:sum(x*y for x,y in zip(tab[j][scale],sign)))
  assert keys[choose]==(older[i]['pick'][k] if k!='body' else g['sides']['full'][k])
  cm['axis_or_update_matches']+=1
 res.append(row)
 cm['topics']+=1;cm['candidates']+=len(tab);cm['uncut']+=int(g['uncut'])
assert cm['topics']==138 and cm['uncut']==127 and cm['axis_or_update_matches']==690
assert all('review/'not in p and 'votes'not in p and 'graded'not in p and 'recovered'not in p for p in used)
of=save('checks/vectors.json',res)
record('checks/binding.json',dict(pins=used,counts=cm,vectors=of,verified=True))
print(dict(cm),of)

