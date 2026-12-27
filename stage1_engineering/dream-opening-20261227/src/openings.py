"""Audit the 459 eligible archived roots. No vote values or judges' scores."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
ks=(1,8,32,1024)
arms='hb'
def dg(x):return hashlib.sha256(x.encode()).hexdigest()
def collect():
 f,m=files('fresh');pr=past('fresh','protocol')
 assert pr['generation']['T']==1 and pr['arms']==dict(h='M1',b='Mf1',j='M1')
 worker=record(f/'src/worker.py',m['src/worker.py'])
 assert 'top_p=1.' in worker.read_text() and 'max_tokens=1024' in worker.read_text()
 banned=set(past('fresh','checks/ballots')['all_risk'])
 qs=[q for q in past('fresh','inputs/questions') if q['id'] not in banned]
 qmap={x['id']:x for x in qs}
 assert len(qmap)==459 and len(banned)==21
 assert all(x['sha256']==dg(x['q']) for x in qs)
 meta={(x['root'],x['arm'],x['slot']):x for x in past('fresh','run/slots') if x['root'] in qmap}
 assert len(meta)==6426
 by_q=defaultdict(lambda:dict(h=[],b=[]));seed=set();n=Counter();bind={};stored={}
 for a in arms:
  for j in range(4):
   job=a+str(j);src=past('fresh','raw/'+job)
   assert (src['arm'],src['vllm'],src['protocol'],src['source'])==(job,'0.6.4.post1',m['protocol.json'],m['src/worker.py'])
   assert src['n']==len(src['rows'])==840 and src['model']=='engineering/judge-stage1-20261119/rebuild/run/models/'+pr['arms'][a]
   for ix,r in enumerate(src['rows']):
    s=r['id']
    if s not in qmap:continue
    q=qmap[s];i=r['slot'];g=by_q[s][a];u=meta[s,a,i]
    assert ix%7==i==len(g) and (u['shard'],u['n'])==(job,ix)
    assert q['seeds'][i]==r['seed']==int(dg(f'dream-fresh-20261216|{s}|{i}')[:8],16)%2147483647
    if a=='h':assert r['seed'] not in seed;seed.add(r['seed'])
    tt=tuple(r['token_ids']);pid=tuple(r['prompt_ids'])
    assert (r['formatted_hash'],pid)==bind.setdefault(s,(r['formatted_hash'],pid))
    assert u['key']==dg(s+'\0'+r['text'].strip()) and u['sha']==r['output_hash']==dg(r['text'])
    assert len(r['text'])==u['chars'] and u['tokens']==len(tt)<=1024 and len(pid)+1024<=4096
    assert u['end']==r['finish']=='stop' and tt[-1]==128001 and 128001 not in tt[:-1]
    assert min(tt)>=0 and max(tt)<128256
    n[a]+=len(tt);g.append(tt)
    stored[s,a,i]=(u['key'],u['excluded'])
 assert len(seed)==3213 and len(by_q)==459 and len(stored)==6426
 assert len(set(bind.values()))==459 and all(len(a)==7 for hh in by_q.values() for a in hh.values())
 return by_q,{s:q['kind'] for s,q in qmap.items()},stored,dict(roots=459,ids=n,seeds=len(seed),paths=len(stored),immutable=pins,complete=6426,paired=True)
def per(x,y):
 # Count all ordered off-diagonal pairs. Mixed allocation: exact sum, divided later by 35.
 same=lambda a,b:sum(a[i]==b[j] for i in range(7) for j in range(7) if i!=j)
 h,b,ht=same(x,x),same(y,y),same(x,y)
 d=sum(u==v for u,v in zip(x,y))
 m=lambda k:sum(len(set(x[j] if j in i else y[j] for j in range(7))) for i in itertools.combinations(range(7),k))
 return dict(h=h,b=b,ht=ht,matched=d,delta=b-h,sq=h+b-2*ht,dup_h=len(set(x)),dup_b=len(set(y)),delta_unique=len(set(y))-len(set(x)),m3=m(3),m4=m(4))
def mean(a):
 n=len(a)
 sums=Counter()
 for row in a:sums.update(row)
 return dict(den=n,h=sums['h']/(n*42),b=sums['b']/(n*42),cross=sums['ht']/(n*42),matched=sums['matched']/(n*7),
     delta=sums['delta']/(n*42),sq=sums['sq']/(n*42),h_count=sums['dup_h']/n,b_count=sums['dup_b']/n,
     m3_count=sums['m3']/(35*n),m4_count=sums['m4']/(35*n),counts=sums,
     more=sum(t['delta_unique']>0 for t in a),same=sum(t['delta_unique']==0 for t in a),less=sum(t['delta_unique']<0 for t in a))
def dot(a,b):return sum(v*b.get(k,0) for k,v in a.items())
def shift(depth,data,buckets):
 tr={s:([u[:depth] for u in a['h']],[u[:depth] for u in a['b']])for s,a in data.items()}
 q={s:per(x,y)for s,(x,y) in tr.items()}
 bins={j:mean([v for k,v in q.items() if buckets[k]==j]) for j in sorted(set(buckets.values()))}
 h=Counter();b=Counter()
 for x,y in tr.values():h.update(x);b.update(y)
 n=len(tr);whole=mean(list(q.values()))
 d=whole['counts'];m=n*(n-1)*49
 dif={'hh':dot(h,h)-d['h']-7*n,'bb':dot(b,b)-d['b']-7*n,'hb':dot(h,b)-d['ht']-d['matched']}
 diff={**dif,'den':m,'delta':(dif['bb']-dif['hh'])/m,'sq':(dif['hh']+dif['bb']-2*dif['hb'])/m}
 diff.update({k+'_rate':v/m for k,v in dif.items()})
 # input order explicit (q keyed in shard order -> sort)
 dt=np.array([[q[s][k] for k in ('delta','sq','delta_unique')]for s in sorted(q)],dtype=np.int64)
 gen=np.random.Generator(np.random.PCG64(20261227));vals=[]
 for i in range(100):vals.append(dt[gen.integers(0,n,size=(200,n))].sum(axis=1))
 r=np.concatenate(vals); ci=np.quantile(r,[.025,.975],axis=0,method='linear')/[42*n,42*n,n]
 return q,dict(full=whole,by=bins,diff=diff,ci=dict(zip(('delta','sq','delta_unique'),ci.T.tolist())))
if __name__=='__main__':
 q,kk,sd,meta=collect()
 scores={};qf={s:{'kind':kk[s]} for s in q}
 for v in ks:
  old,sc=shift(v,q,kk);scores[str(v)]=sc
  for s,row in old.items():qf[s][str(v)]=row
 receipt=write('checks/primary.json',dict(values=scores,roots=qf,source=meta,method=sha(Path(__file__)),kernel=sha(R/'src/ledger.py'),reps=20000,seed=20261227))
 print(receipt)
