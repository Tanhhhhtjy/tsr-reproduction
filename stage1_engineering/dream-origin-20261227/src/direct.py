from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
pin()
check(A/'DIRECT.md','85c785fa4b8c7b7e4499a43438d615ce4f9b8a92a2ddeea79170f65b0fe16cbd')
roles=old('roles','checks/linked.json')
assert old('roles','checks/vote-audit.json')['verified']
t=get('checks/trace.json')
assert sha(R/'checks/trace.json')==get('checks/trace-seal.json')['traces']
cases={}
def sign(z):return 'B'if z>0 else 'H'if z<0 else 'equal'
for i in sorted(t.keys() & roles.keys(),key=int):
 h=roles[i];vs=h['votes']['B>H']
 assert h['keep'] and h['votes']['H>B']==[None if x==None else -x for x in vs]
 verdict='B'if all((x or 0)>0 for x in vs)else 'H'if all((x or 0)<0 for x in vs)else 'undecided'
 x,y=[t[i]['answers'][h['ids'][k]]for k in 'BH']
 assert x['used']==False and y['used']==True
 nb,nh=x['n'],y['n']
 z=x['change'][str(nb)]-y['change'][str(nh)]
 cases[i]=dict(first32=sign(x['change']['32']-y['change']['32'])if min(nb,nh)>=32 else None,body=sign(z),votes=verdict)
def counts(mode):
 mats={x:{y:0 for y in ['H','B','equal']}for x in ['B','H','undecided']}
 for i,j in cases.items():
  if mode!='body_all' and j['first32']==None:continue
  mats[j['votes']][j['body' if mode=='body_all' else mode]]+=1
 return mats
out=dict(seen_topics=len(t),linked=len(cases),excluded=sorted(t.keys()-cases.keys()),matrices={k:counts(k)for k in ['body_all','body','first32']},pins=used)
save('checks/direct.json',dict(**out,items=cases))
print(out['linked'],out['matrices'])
