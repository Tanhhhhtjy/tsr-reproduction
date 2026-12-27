import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Abstention probes are secondary, never a treatment for promotion."""
from collections import Counter,defaultdict
from fractions import Fraction
stamp='e4ecc3aec0b0e894bbe5c5819a578d59859c8a52db75048d9348bc930e6af092'
def policy(j,s):
 if j==s and j is not None:return 'same',j
 if j is not None and s is not None:return 'conflict',None
 return ('joint' if j is not None else 'split' if s is not None else 'neither'),None
def tally(rows):
 result={};bykind=defaultdict(list)
 for k in rows:bykind[k['mode']].append(k)
 for a in ['joint','split','same']:
  v=lambda t:0 if t[a]==None else 1 if t[a]==t['correct']else -1
  counted=Counter(v(t)for t in rows)
  supplied=counted[1]+counted[-1]
  result[a]=dict(supplied=supplied,right=counted[1],wrong=counted[-1],abstain=counted[0],precision=counted[1]/supplied if supplied else None,
     allfour=sum(all(v(t)==1 for t in rows if t['source']==rt)for rt in set(k['source']for k in rows)),ever_wrong=len(set(k['source']for k in rows if v(k)==-1)))
 for a in ['joint','split']:
  x=result[a];both=result['same']
  fewer=x['wrong']-both['wrong'];miss=x['right']-both['right']
  assert fewer>=0 and miss>=0 and x['supplied']-both['supplied']==fewer+miss
  x.update(fewer_error=fewer,also_lose=miss,cost_above=str(Fraction(miss,fewer)) if fewer else None)
 total={k:dict(n=len(v),joint=sum(r['joint']==r['correct'] for r in v),split=sum(r['split']==r['correct']for r in v))for k,v in bykind.items()}
 result['partitions']=total
 result['same_unlisted']=sum(x['outside'] for x in rows)
 return result
def lock():
 assert sha(A/'AGREEMENT.md')==stamp
 s=read('checks/pick-seal.json')
 assert s['picks']==sha(R/'checks/picks.json')
 target=[]
 for t in read('checks/picks.json'):
  j,u=t['joint'],t['split']
  mode,a=policy(j['index'],u['index'])
  shared=bool(mode=='neither'and j['readable'] and u['readable'] and j['pred']==u['pred'])
  target.append(dict(source=t['source'],id=t['combined'],joint=j['index'],split=u['index'],same=a,mode=mode,outside=shared))
 assert len(target)==128
 d=save('checks/agreement-decisions.json',dict(policy=stamp,impl=sha(Path(__file__)),picks=s['picks'],rows=target))
 if not (R/'checks/agreement-seal.json').exists():
  assert not (R/'results.json').exists()
  save('checks/agreement-seal.json',dict(digest=d,time=now()))
 assert read('checks/agreement-seal.json')['digest']==d
def score():
 assert read('checks/agreement-seal.json')['digest']==sha(R/'checks/agreement-decisions.json')
 data=read('checks/agreement-decisions.json')
 assert data['impl']==sha(Path(__file__))
 measured={t['view']:t for t in read('checks/by-state.json')}
 for r in data['rows']:
  t=measured[r['id']];r['correct']=t['label']
  assert t['group']==r['source']
  assert t['joint']['pick']==r['joint'] and t['split']['pick']==r['split']
 x=tally(data['rows'])
 assert x['same']['allfour']==read('results.json')['by_source']['both']
 print(save('checks/agreement.json',dict(locked=sha(R/'checks/agreement-decisions.json'),output=x,route_change=False)),x)
def tests():
 for j in [None,0,1,2,3]:
  for s in [None,0,1,2,3]:
   m,v=policy(j,s)
   assert (m=='same')==(v!=None)==(j!=None and s==j)
 r=[dict(joint=j,split=s,correct=y,same=policy(j,s)[1],mode=policy(j,s)[0],source='a',outside=False) for j,s,y in [(None,0,0),(1,1,1),(2,2,1),(3,2,2)]]
 m=tally(r)
 assert m['same']['supplied']==2 and m['same']['wrong']==1 and m['joint']['fewer_error']==1 and m['joint']['also_lose']==0 and m['split']['cost_above']==None
if __name__=='__main__':
 tests()
 if sys.argv[1]=='lock':lock()
 elif sys.argv[1]=='score':score()
 else:assert sys.argv[1]=='test'
