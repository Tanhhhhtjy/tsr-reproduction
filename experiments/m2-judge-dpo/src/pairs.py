"""Pair selection in a distinct CPU process. The release outcome columns are inaccessible."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
def visible():
 assert read(K/'routing.json')['binding']==file(META)
 qs={z['uid']:z['question']for z in rows(pin(Q))}
 assert len(qs)==768 and collections.Counter(u.split('_')[0]for u in qs)==dict(qa3=373,qa4=395)
 table={r['pool_id']:r for r in rows(pin(SELECTION))}
 pools={r['pool_id']:r for r in rows(pin(POOL))}
 assert set(pools)==set(table) and len(table)==3072
 out={}
 for p in rows(META):
  assert set(p)=={'uid','pool_id','arm','scores','selected'}
  k,u,a=p['pool_id'],p['uid'],p['arm'];pool=pools[k];pick=table[k]
  assert qs[u]==pool['question'] and pool['uid']==u==pick['uid'] and (u,a)not in out
  assert [t['slot']for t in pool['candidates']]==list(range(7))
  texts=tuple(t['text']for t in pool['candidates'])
  out[u,a]={'pid':k,'texts':texts,'scores':p['scores'],'original':p['selected'],
     'hi':pick['chosen_slot'],'lo':pick['rejected_slot'],'gap':pick['direct_delta']}
 assert len(out)==1536 and set(qs)=={u for u,a in out if a=='M1'}=={u for u,a in out if a=='B'}
 return qs,out
def choose(a,m,b):
 p=m if a==2 else b
 if a==1:
  i=b['original']
  if i is None:return 'no_selected'
  allowed=[j for j,t in enumerate(m['texts'])if t.strip()]
  if not allowed:return 'no_nonempty_negative'
  j=min(allowed,key=lambda j:(m['scores'][j],j))
  if b['scores'][i]<=m['scores'][j]:return 'nonpositive_score_gap'
 else:
  assert a in [2,3,4]
  i,j=p['hi'],m['lo']
  if i is None or j is None:return 'missing_slot'
  if p['gap']is None or p['gap']<.30:return 'positive_pool_delta'
  if m['gap']is None or m['gap']<.30:return 'negative_pool_delta'
 x,y=p['texts'][i],m['texts'][j]
 if not x.strip()or not y.strip():return 'empty'
 if len(x)>2500:return 'over_chosen'
 if x==y:return 'same'
 if a in (2,3) and abs(len(x)-len(y))>300:return 'length'
 assert x.strip()!=y.strip()
 assert a==1 or len(y)<=2500
 return i,j
def construct():
 cpu();guard()
 qs,bank=visible();stats={};chosen={}
 for a in (1,2,3,4):
  tally=collections.Counter();out=[];ids=[];pos=[];neg=[]
  for u,q in qs.items():
   m,b=bank[u,'M1'],bank[u,'B']
   z=choose(a,m,b)
   if isinstance(z,str):tally[z]+=1;continue
   p=m if a==2 else b;i,j=z
   x,y=p['texts'][i],m['texts'][j]
   pos.append(len(x));neg.append(len(y))
   out.append(dict(uid=u,user=q,positive=x,negative=y))
   ids.append(dict(uid=u,left=[p['pid'],i],right=[m['pid'],j],chars=[len(x),len(y)],
       hashes=[th(q),th(x),th(y)],selector=([p['scores'][i],m['scores'][j]]if a==1 else [p['gap'],m['gap']])))
  assert sum(tally.values())+len(out)==768
  save_rows(F/f'arm-{a}.jsonl',out);save_rows(F/f'slots-{a}.jsonl',ids)
  n=len(out);chosen[a]={z['uid']:z for z in out}
  stats[a]=dict(name=NAMES[a],n=n,drop_first=dict(tally),length_change=(sum(pos)-sum(neg))/n,
          rejected_over_2500=sum(k>2500 for k in neg),length_extrema=[max(pos),max(neg)],steps=math.ceil(n/8))
  print(a,stats[a],flush=True)
 assert list(chosen[3].values())==[v for v in chosen[4].values()if abs(len(v['positive'])-len(v['negative']))<=300]
 paths=[F/f'{k}-{a}.jsonl'for a in range(1,5)for k in ['arm','slots']]
 overlap=[[len(set(chosen[a])&set(chosen[b]))for b in chosen]for a in chosen]
 lock=K/'training-lock.json'
 doc=dict(clock=read(lock)['clock']if lock.exists()else now(),source={k.name:file(k)for k in (SELECTION,POOL,Q,META)},
  training=hashes(paths),rules=file(Path(__file__)),stats=stats,overlap=overlap,weights='unit',no_quality_fields=True)
 dump(lock,doc)
 print('locked',file(lock),'overlap',overlap)
if __name__=='__main__':construct()
