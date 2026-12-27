"""Descriptive cross-tabulation of the prespecified fact shift and old/new decision, after independent audit."""
from pathlib import Path
import collections,sys,os,json,hashlib
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
rd=lambda p:json.loads((R/p).read_bytes())
sha=lambda p:hashlib.sha256((R/p).read_bytes()).hexdigest()
s=rd('summary.json')
assert s['rows']==sha('checks/sources.json') and rd('checks/independent.json')['decision']==s['decision']
data=rd('checks/sources.json')
names=['both','still_fixed','wrong_shift','unreadable']
def state(r):
 x,y=r['d']
 if not all(r['ok']):return 'unreadable'
 if x>0 and y<0:return 'both'
 if x>y:return 'still_fixed'
 return 'wrong_shift'
tables={}
for cat in ['all','math','rule','front','back','near','far','left','sum','box','bin']:
 w=[r for r in data.values()if cat in ('all',r['domain'],r['kind'],r['placement'],r['distance'])]
 aa={}
 for f in ('short','prose'):
  for m in ('native','similarity'):
   c=collections.Counter(state(r[f][m])for r in w)
   assert c['both']==s['groups'][cat][f][m]['both'] and sum(c.values())==len(w)
   for r in w:
    d=r[f][m];a,b=d['d']
    assert d['solved']==(all(d['ok'])and a-b>abs(a+b))
    assert d['upper']==(all(d['ok'])and a>b)
   assert c['both']+c['still_fixed']==s['groups'][cat][f][m]['positive_shift']
 for i,u,v in [('native_length',('short','native'),('prose','native')),('signal_length',('short','similarity'),('prose','similarity')),('change',('prose','native'),('prose','similarity'))]:
  matrix={k:{j:0 for j in names}for k in names}
  for r in w:matrix[state(r[u[0]][u[1]])][state(r[v[0]][v[1]])]+=1
  ref=s['groups'][cat]
  pair=(ref['when_extended'][u[1]] if i!='change'else ref['prose']['vs_native'])['sources']
  assert matrix['both']['both']==pair['kept']
  assert sum(v for k,v in matrix['both'].items()if k!='both')==pair['loss']
  assert sum(v['both']for k,v in matrix.items()if k!='both')==pair['gain']
  aa[i]=matrix
 tables[cat]=aa
out=dict(tables=tables,code=sha('src/conditions.py'),summary=sha('summary.json'),scope='descriptive; no new model or decision',
 labels=dict(both='A>B then A<B',still_fixed='A minus B decreases but not across zero strictly',wrong_shift='A minus B does not decrease',unreadable='a required answer was invalid'))
target=R/'checks/conditions.json';body=(json.dumps(out,indent=1,sort_keys=True)+'\n').encode()
if target.exists():assert target.read_bytes()==body
else:
 assert not (R/'SHA256SUMS').exists()
 with target.open('xb')as lock:lock.write(body)
print(tables['all']['signal_length'])
