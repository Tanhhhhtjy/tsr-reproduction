from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
PINS['p']=('dream-opening-20261227','095a16dc934f0339943f4c0614fbaf5ee8f5c27e2696c915e5de868fdd798d56')
ARM='HT'
worlds=('HH','HT','TH','TT')
def requests():
 p0=past('p','checks/primary')
 roots=set(p0['roots'])
 assert len(roots)==459 and roots==set(past('fresh','run/order'))-set(past('fresh','checks/ballots')['all_risk'])
 items=defaultdict(dict);h=lambda s:hashlib.sha256(s.encode()).hexdigest()
 scores={x['key']:x['score'] for x in past('fresh','run/scores') if x['root']in roots}
 pool={r['root']+r['arm']+str(r['slot']):r for r in past('fresh','run/slots') if r['root']in roots}
 for a,b in zip(ARM,'hb'):
  for sh in range(4):
   for x in past('fresh','raw/'+b+str(sh))['rows']:
    s=x['id']
    if s not in roots:continue
    i=x['slot'];key=h(s+'\0'+x['text'].strip())
    v=pool[s+b+str(i)]
    assert v['key']==key and v['sha']==h(x['text'])
    assert i in range(7) and x['finish']=='stop' and x['token_ids'][-1]==128001
    assert len(x['token_ids'])>=8
    assert (a,i)not in items[s]
    items[s][a,i]=dict(key=key,seed=x['seed'],prompt=len(x['prompt_ids']),ph=x['formatted_hash'],len=len(x['text']),nt=len(x['token_ids']),
      score=scores.get(key),pref=x['token_ids'][:8],bad=v['excluded'])
    assert (key in scores)==(v['excluded']is None)
 return items,p0
def structure():
 items,p0=requests()
 roots={}
 for s,q in sorted(items.items()):
  same=[]
  assert len(q)==14 and len({z['ph'] for z in q.values()})==1 and len({z['key']for z in q.values()})==14
  for i in range(7):
   h,t=q['H',i],q['T',i]
   assert h['seed']==t['seed']
   same.append(int(h['pref']==t['pref']))
  assert sum(same)==p0['roots'][s]['8']['matched']
  d={}
  for w in worlds:
   seq=[q[w[v],i] for i,v in enumerate(same)]
   full=[r['key'] for r in seq]
   usable=[r for r in seq if r['bad']==None]
   assert len(full)==len(set(full))==7 and not any(u['len']>2500 for u in usable)
   winner=max((r for r in usable if r['score']is not None),key=lambda r:r['score'],default=None)
   d[w]={'pick':winner['key'] if winner else None,'legal':[r['key']for r in usable],'slots':full,
      'cost':dict(eligible=len(usable),overcap=sum(r['bad']=='overcap'for r in seq),
            chars=sum(r['len']for r in seq),answer_tokens=sum(r['nt']for r in seq),prefill_both=2*q['H',0]['prompt'],
            discarded_tokens=56 if w[0]!=w[1]else 0)}
  assert set(d['HH']['slots']+d['TT']['slots'])==set(d['HT']['slots']+d['TH']['slots'])
  roots[s]=dict(kind=p0['roots'][s]['kind'],same=same,worlds=d)
 pp=sum(sum(t['same'])for t in roots.values())
 assert pp==1729
 print(write('checks/layout.json',dict(code=sha(Path(__file__)),parents=pins,paired=pp,roots=roots)))
if __name__=='__main__':structure()
