"""Include unsuccessful attempts. For every draft assignment, retain its status across prefix sizes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
orig=get('checks/paired-slots.json');d=get('checks/counts.json')
assert d['rows']==f(R/'checks/slots.json') and get('checks/binding.json')['rows']==f(R/'checks/paired-slots.json')
def extend(z,a,V):
 ss=z[a]['slots'];legal=[v['slot'] for v in ss if v['grade']]
 known={v['slot'] for v in ss if v['grade']=='Y'};unknown=[v['slot'] for v in ss if v['grade']=='?']
 assert len(unknown)<=6
 def winner(idxs):
  return max(idxs,key=lambda i:ss[i]['score']) if idxs else None
 joint=V['joint'];c=winner(joint)
 results=[defaultdict(list) for _ in range(7)];common=[]
 for mask in range(1<<len(unknown)):
  yes=known|{p for j,p in enumerate(unknown) if mask&(1<<j)}
  assert (bool(yes),int(winner(legal) in yes))==(z[a]['cover'],z[a]['passed'])
  common.append(int(any(p in yes for p in joint) and c not in yes))
  for m,r in enumerate(results):
   valid=[i for i in legal if i<=m]
   first=int(0 in yes);sub=int(bool(valid) and valid[0] in yes);top=int(winner(valid) in yes);anyone=int(any(i in yes for i in valid))
   for k,num in [('first',first),('legal',sub),('score',top),('found',anyone),('backfill',sub-first),('by_scoring',top-sub),('lost',anyone-top),('relative_first',top-first)]: r[k].append(num)
 return dict(sets=1<<len(unknown),trace=[{k:[min(v),max(v)] for k,v in x.items()} for x in results],miss=[min(common),max(common)])
def build(z,V):
 assert z['root']==V['root']
 f0=[z[a]['slots'][0] for a in 'hb']
 flag=''.join('1' if s['grade'] else '0' for s in f0)
 return dict(root=z['root'],kind=z['kind'],class0=flag,top0=all(s['score']==5 for s in f0),
  selected_equal=(str(z['h']['pick']) if V['same_first'] else '-'),both=V['both_kept'],
  h=extend(z,'h',V),b=extend(z,'b',V))
rows=[build(s,t) for s,t in zip(orig,get('checks/slots.json'),strict=True)]
def margin(t,fn):
 H,B=[[sum(fn(z[a])[k] for z in t) for k in range(2)] for a in 'hb']
 return dict(h=H,b=B,delta=[B[0]-H[1],B[1]-H[0]])
def getvar(t,j,k):return margin(t,lambda w:w['trace'][j-1][k])
def sub(t):
 return dict(n=len(t),slot0=getvar(t,1,'first'),end=getvar(t,7,'score'),d_to_end=getvar(t,7,'relative_first'))
def aggregate():
 out=dict(all=[{k:getvar(rows,j,k) for k in rows[0]['h']['trace'][0]} for j in range(1,8)])
 out['mask']={k:sub([z for z in rows if z['class0']==k]) for k in ['11','10','01','00']}
 out['max0']=sub([z for z in rows if z['top0']])
 out['both_same']={k:sub([z for z in rows if test(z)]) for k,test in [('first',lambda z:z['selected_equal']=='0'),('after',lambda z:z['selected_equal'] not in ('0','-')),('kept_diff',lambda z:z['both'] and z['selected_equal']=='-'),('one_changed',lambda z:not z['both'])]}
 out['shared_miss']=margin(rows,lambda v:v['miss'])
 out['types']={k:sub([z for z in rows if z['kind']==k]) for k in ('concept','plan','creative')}
 u=d['motion']['10']['hit']['h'];v=d['motion']['01']['hit']['b']
 gap=[u[0]-v[1],u[1]-v[0]]
 out['original_exclusive']=dict(shared_h=u,shared_b=v,remaining_difference_h_minus_b=gap,absent_counterpart_h_minus_b=[21-gap[1],21-gap[0]])
 for name,arm in [('10','h'),('01','b')]:assert all(k.endswith('/overcap') for k in d['motion'][name]['removals'][arm])
 assert out['all'][-1]['score']==d['grouped']['all']['top']['full']
 assert out['all'][-1]['found']==d['grouped']['all']['hit']['full']
 assert out['all'][-1]['legal']['h']==[172,183] and out['all'][-1]['legal']['b']==[182,196]
 return out
out=aggregate()
save('checks/first.json',dict(code=f(Path(__file__)),plan=f(A/'FIRST.md'),source=f(R/'checks/counts.json'),rows=save('checks/first-rows.json',rows,False),aggregate=out,traces=sum(v[a]['sets'] for v in rows for a in 'hb')))
for k in ['mask','both_same','max0','shared_miss','original_exclusive']:print(k,out[k])
for j,z in enumerate(out['all']): print(j+1,z['score'],z['found'])

