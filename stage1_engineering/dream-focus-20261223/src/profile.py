"""Seal ranks over every possible window without passing focal coordinates, grades or chronology to the scorer."""
from pathlib import Path
import sys,bisect
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
verify()
def vector(a,b,w=24):
 # Both stored streams contain binary32 natural-log probabilities. Use exact integer window sums in 2**-149 units.
 n=len(a);w=min(n,w)
 def scale(x):
  p,q=float(x).as_integer_ratio()
  return p*(2**149//q)
 va=list(map(scale,a));vb=list(map(scale,b))
 assert len(va)==len(vb) and n
 def rank(t):
  prefix=[0]
  for i in t:prefix.append(prefix[-1]+i)
  sums=[prefix[i]-prefix[i-w]for i in range(w,n+1)]
  s=sorted(sums)
  return [2*len(s)-bisect.bisect_left(s,k)-bisect.bisect_right(s,k)for k in sums]
 return dict(net=rank([x-y for x,y in zip(va,vb)]),full=rank(va),blind=rank(vb))
assert vector([1,1,3],[0,0,1],2)=={'net':[3,1],'full':[3,1],'blind':[3,1]}
assert vector([1,2],[1,2])==dict(net=[1],full=[1],blind=[1])
assert vector([-1,-2,-3,-4],[-1,-2,-3,-4],1)['net']==[4]*4
assert vector([0,1,1],[-2,0,0],1)['net']==[1,4,4]
pair=arch(L,'checks/local-bound.json')['events']
members=sorted((a['root'],a[k]['answer']) for a in pair for k in ('N','Y'))
assert len(set(members))==len(members)==86
del pair
structured=arch(H,'inputs/layouts.json')
ob={v['id']:v for v in arch(H,'raw/M1.json')['rows']}
orders={v['uid']:v for v in arch(Q,'raw/read.json')['rows']}
jobs=arch(Q,'inputs/sequences.json')
checks={(v['topic'],v['uid']):v for v in arch(Q,'checks/answers.json')}
maps=arch(Q,'private/map.json')
idx={(d['i'],d['k']):d for d in maps}
assert len(idx)==len(maps)
values={};n=windows=0
for i,ans in members:
 d=idx[i,ans];x=structured[i];cs=x['candidates']
 j,=[j for j,c in enumerate(cs)if c['answer']==ans]
 suffix=cs[j]['suffix'];prefix=x['prefix']
 assert d['layout']==digest(canon([prefix,suffix]))
 assert d['body_offset']==5 and cs[j]['untrimmed']==len(suffix)
 body=suffix[5:-3];assert len(body)==d['n'] and digest(canon(body))==d['body']
 off=5+sum(len(v['suffix'])for v in cs[:j])
 file=arch(H,'raw/M1/'+i+'.npz',False)
 assert d['full']==dict(archive=str(file.relative_to(P)),start=off) and sha(file)==ob[i]['archive']
 with np.load(file,allow_pickle=False)as v:
  a=v['log'][off:off+len(body),2]
 uid=d['blind']['uid'];ix=d['blind']['index'];job=jobs[uid];info=orders[uid]
 assert job['targets'][ix]==body and digest(canon(job))==info['pin']
 l,r=d['qspan']
 assert digest(canon(prefix[l:r]))==d['query_ids']and r-l==d['tq']
 full=prefix+suffix[:5]+body[:-1]
 left=prefix+suffix[:5]
 assert job['ids']==full[:l]+full[r:] and job['pos']==list(range(l))+list(range(r,len(full)))
 assert job['n0']==len(left)-(r-l) and job['pos'][job['n0']-1]==len(left)-1
 assert digest(canon([job[k]for k in ('ids','pos','n0')]))==uid
 file=arch(Q,'raw/'+uid+'.npz',False)
 assert sha(file)==info['sha256'] and info==arch(Q,'raw/'+uid+'.json')
 with np.load(file,allow_pickle=False)as v:
  b=v['log'][ix,:,2]
 assert a.dtype==b.dtype==np.float32 and len(a)==len(b)==len(body)
 assert np.isfinite(a).all() and np.isfinite(b).all()
 ref=checks[i,ans]
 assert math.fsum(a)/len(a)==ref['full'] and math.fsum(b)/len(b)==ref['blind']
 assert len(a)==ref['n'] and math.fsum(a.astype('float64')-b)/len(a)==ref['value']
 u=vector(a,b);m=len(u['net'])
 assert all(len(v)==m and sum(v)==m*m for v in u.values()) and m==max(1,len(a)-23)
 assert ans not in values
 values[ans]=dict(s=u,n=len(a),m=m,copy=d['copy'],trim=d['trim'],body=d['body'],layout=d['layout'])
 n+=len(a);windows+=m
pin=save('checks/profiles.json',values)
s=dict(profiles=pin,answers=len(members),positions=n,windows=windows,branches=3,inputs=pins,plan=sha(R/'preregister.json'),source={k:sha(R/'src'/k)for k in ('profile.py','base.py')})
print({k:v for k,v in s.items() if k not in ('inputs','source')})
print(save('checks/lock.json',s))

