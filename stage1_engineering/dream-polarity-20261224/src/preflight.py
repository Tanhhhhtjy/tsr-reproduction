"""Test the fixed arithmetic, aliases, signs, packet uniqueness and stopping boundaries without model outputs."""
import sys, pathlib, re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from metric import *
def run():
 plan()
 spec=read('inputs/definition.json')
 assert check_assets()['versions']==spec['versions']
 assert gatetests()==9
 assert upper(11,5)>.05>=upper(12,4)and upper(21,11)>.05>=upper(22,10)
 li=old(C,'inputs/instrument.json')
 known={digest(canon(r['ids']))for r in li}
 known.update(digest(canon(w['tokens']))for w in old(X,'inputs/layouts.json'))
 seen=set(); lengths={}; new={}
 for st,n in zip('AB',[32,256]):
  p=read('checks/'+st+'-binding.json')
  for k,h in p['inputs'].items():bind(P/k,h)
  assert p['layout']==sha(R/f'inputs/{st}.json') and p['keymap']==sha(R/f'private/{st}.json') and p['definition']==sha(R/'inputs/definition.json')
  data=read('inputs/'+st+'.json')
  assert set(data)==set(read(f'private/{st}.json')) and len(data)==n
  for uid,x in data.items():
   pairids=[x['pre']+v for v in x['tail']]
   y,z=pairids
   assert len(y)==len(z) and len(x['tail'][0])==len(x['tail'][1])==16 and y[0]==128000
   assert [list(t)for t in zip(y,z)if t[0]!=t[1]]==[spec['switch']]
   assert x['physical']==[digest(canon(r))for r in pairids]and digest(canon(pairids))==uid
   assert seen.isdisjoint(x['physical'])
   seen.update(x['physical'])
  new[st]=len(data)*2
 assert seen.isdisjoint(known) and len(seen)==576
 key=old(C,'private/control-key.json')
 for r in li:
  q,a=r['q'],r['a'];g=key[r['id']]['group']
  if g=='fact':ok=q.split('painted ')[1].split('.')[0]==a.split()[-1][:-1]
  if g=='extra':ok=q.split()[4]==a.split()[-1][:-1]
  if g=='omission':ok='chair' in a and a.split()[3][:-1]==q.split()[4]and a.split()[7][:-1]==q.split()[8]
  if g=='sum':ok=sum(map(int,re.findall(r'\d+',q)))==int(a.split()[-1][:-1])
  assert ok==(key[r['id']]['expected']=='N'),g
 def mock(y):
  return dict(pass_q=dict(first='Y',L=y),fail_q=dict(first='N',L=-y),call='P' if y>0 else 'F',valid=True,s=y)
 a={u:mock(1 if key[v]['expected']=='N'else -1)for u,v in read('private/A.json').items()}
 assert test_a(a)['passed']
 for i,u in enumerate(a):
  a[u]=dict(mock(1),valid=False,call='U')
  assert test_a(a)['allow_B']==(i<2)
  if i==2:break
 amap=read('private/B.json')
 def simulated(n,m,invalid=0):
  d={}
  for i,(uid,v)in enumerate(amap.items()):
   src,state=v.split('|');fam,num=src.split('-')
   yes=state in ('A','both');idx=sorted({k.split('|')[0] for k in amap.values()if (k.split('-')[0]in ('add','remain'))==(fam in ('add','remain'))}).index(src)
   if idx>=(n if fam in ('add','remain')else m):yes=not yes
   d[uid]=mock(1 if yes else -1)
   if i<invalid:d[uid].update(call='U',valid=False)
  return test_b(d)
 assert simulated(22,22)['passed'] and not simulated(21,22)['passed'] and not simulated(22,21)['passed']
 assert simulated(32,32,12)['passed'] and not simulated(32,32,13)['passed']
 assert simulated(32,32)['totals']['relevant_flip']==128 and simulated(0,0)['totals']['wrong_flip']==128
 assert simulated(0,0)['totals']['nuisance']==0
 a=dict(archive_unique_layouts=len(known),new=new,intersections=len(seen&known),one_token_changes=len(seen)//2,verified_a_labels=len(key),fixtures=9,gate_boundaries='PASS',signs='PASS',plan=sha(A/'DECISION.md'),input_pins=pins)
 print('PASS',save('checks/preflight.json',a),new,flush=True)
if __name__=='__main__':run()
