"""How many topics already had an approved answer if we could inspect exactly two?
Everything is an archived decision. No new answer, rating or quality vote."""
import sys,os,math,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
import numpy as np
def exact(x,y):
 n=x+y
 return min(1.,2*sum(math.comb(n,k) for k in range(min(x,y)+1))/(2**n))
def conf(rows,fn):
 rng=np.random.default_rng(20261221)
 sims=np.zeros(100000,dtype='i4')
 for sector in ['concept','plan','creative']:
  zz=[fn(x) for x in rows if x['kind']==sector]
  if not zz:continue
  hist=np.bincount(np.array(zz)+1,minlength=3)
  t=rng.multinomial(len(zz),hist/len(zz),size=100000)
  sims+=t[:,2]-t[:,0]
 sims.sort()
 return [int(sims[k]) for k in [2499,97499]]
def test(rows):
 a=sum(x['same_only'] for x in rows);b=sum(x['next_only'] for x in rows)
 both=sum(x['both'] for x in rows);neither=sum(x['miss'] for x in rows)
 n=len(rows);h=sum(x['picked'] for x in rows)
 assert a+b+both+neither+h==n
 ci=conf(rows,lambda r:int(r['next_only'])-int(r['same_only']))
 def seq(base):
  got=[sum(0<t<=k for t in base) for k in range(1,8)]
  return dict(first=[got[0]]+[u-v for u,v in zip(got[1:],got)],cumulative=got,observed=sum(t>0 for t in base))
 def charged():
  return [sum(k<=t['n_available'] and (t['got_at']==0 or k<=t['got_at']) for t in rows) for k in range(1,8)]
 def hard(side):
  cc=Counter(x[side] for x in rows if x['picked'])
  gain=sum(not x['picked'] and x[side]=='Y' for x in rows)
  low=cc['N']+cc['U'];high=low+cc['?']
  return dict(gains=gain,loss_min=low,loss_max=high,unobserved_alt=cc['?'],no_alt_keep=cc['-'],confirmed_keep=cc['Y'],net_min=gain-high,net_max=gain+sum(not x['picked'] and x[side]=='?' for x in rows)-low)
 return dict(n=n,first=h,first_nonpass=n-h,only_same=a,only_later=b,both_extra=both,neither=neither,
   alt_found=a+both,next_found=b+both,coverage_alt=h+a+both,coverage_next=h+b+both,
   delta=b-a,delta_pp=100*(b-a)/n,ci=ci,ci_pp=[100*k/n for k in ci],exact2=exact(a,b),
   unique_found_by_either=h+a+b+both,ceiling_at_seven=seq([x['got_at'] for x in rows]),checks_by_stage=charged(),
   only_full_extra=dict(low=h+sum(not x['picked'] and x['same5']=='Y' for x in rows),high=h+sum(not x['picked'] and x['same5'] in ['Y','?'] for x in rows),unseen_nonpass=sum(not x['picked'] and x['same5']=='?' for x in rows),no_extra=sum(x['same5']=='-' for x in rows)),
   blind_swap_if_available=dict(extra=hard('alt'),later=hard('next'),tied=hard('same5')),
   distinct_second=Counter(x['distinct'] for x in rows),alt_grade=Counter(x['alt_grade'] for x in rows if x['alt']!='-'),
   incremental_only_full_current=sum(x['alt']!='-' and x['alt_grade']==5 and not x['picked'] and x['alt']=='Y' for x in rows),
   first_and_next_same=sum(x['nextSame'] for x in rows),alt_and_next_same=sum(x['sameLater'] for x in rows),
   slot0_missing=sum(t['default']=='-' for t in rows),alt_missing=sum(t['alt']=='-' for t in rows),later_missing=sum(t['next']=='-' for t in rows))
def build():
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 decision=hfile(A/'RESERVE.md')
 ph=archive(F,'protocol.json')
 frozen=archive(F,'checks/preblind.json')
 a=archive(F,'checks/ballots.json')
 labels=archive(F,'run/votes.json')
 walk=archive(F,'run/walk.json')['visited']
 slots=archive(F,'run/slots.json');order=archive(F,'run/order.json')
 tab=archive(F,'run/questions-measured.json')
 for key,path in [('preblind','checks/preblind.json'),('walk','run/walk.json'),('vote_map','run/votes.json')]:
  assert a[key]==hfile(F/path)
 for g,pin in a['hashes'].items():assert pin==hfile(F/('checks/'+g+'-joined.json'))
 denied=set(a['all_risk'])
 scores={t['key']:t['score'] for t in archive(F,'run/scores.json') if t['root'] not in denied}
 pool=defaultdict(dict)
 for t in slots:
  if t['root'] not in denied and t['excluded'] is None:pool[t['root'],t['arm']][t['slot']]=t['key']
 def state(k):
  if not k:return '-'
  if k not in labels:return '?'
  y=labels[k]
  return 'Y' if y==['Y','Y'] else 'N' if y==['N','N'] else 'U'
 out=[]
 for r in tab:
  i=r['root'];assert i not in denied
  for side in 'hb':
   ss=pool[i,side]
   vv=[ss[k] for k in sorted(ss)]
   assert len(set(vv))==len(vv)<=7
   first=max([k for k in vv if scores[k]!=None],key=lambda k:scores[k],default=None)
   assert first==order[i][side]['first'] and (first is not None or not vv)
   others=sorted((k for k in vv if k!=first),key=lambda k:sha('dream-fresh-extra/'+side+'/'+i+'/'+k))
   seq=([first] if first else [])+others
   assert seq==order[i][side]['order']
   upto=next((x+1 for x,k in enumerate(seq) if state(k)=='Y'),0)
   assert walk[i][side]==seq[:(upto or len(seq))] and all(state(k)!='?' for k in walk[i][side])
   assert bool(upto)==r[side]['cover'] and (upto==1)==r[side]['choose']
   assert len(vv)==r[side]['available']
  seq=order[i]['h']['order']
  h=order[i]['h']['first'];b=order[i]['b']['first']
  j=seq[1] if len(seq)>1 else None
  j5=next((k for k in seq[1:] if scores[k]==5),None)
  got=next((x+1 for x,k in enumerate(seq) if state(k)=='Y'),0)
  first=state(h);ok=first=='Y'
  assert not h or scores[h]==5
  if not ok: assert state(j)!='?'
  assert state(h)!='?' and state(b)!='?'
  Awin=state(j)=='Y';Bwin=state(b)=='Y'
  out.append(dict(root=i,kind=r['kind'],n_available=len(seq),got_at=got,picked=ok,default=first,alt=state(j),next=state(b),same5=state(j5),alt_grade=scores.get(j),
   keys=dict(first=h,alt=j,same5=j5,later=b),all5=len(seq)>=2 and all(scores[k]==5 for k in seq),
   same_only=not ok and Awin and not Bwin,next_only=not ok and Bwin and not Awin,
   both=not ok and Awin and Bwin,miss=not ok and not Awin and not Bwin,
   distinct=(('H' if j else '-')+('B' if b and b!=h else '-')),nextSame=bool(h and b==h),sameLater=bool(j and j==b)))
 assert len(out)==len(set(x['root'] for x in out))==459
 assert sum(x['got_at']>0 for x in out)==311 and sum(x['picked'] for x in out)==178
 return out,decision
if __name__=='__main__':
 out,decision=build();items=write('checks/reserve-rows.json',out)
 groups=dict(all=out,full=[x for x in out if x['all5']],other=[x for x in out if not x['all5']],**{g:[x for x in out if x['kind']==g] for g in ['concept','plan','creative']},**{g:[x for x in out if x['default']==g] for g in ['N','U','Y','-']})
 res={k:test(z) for k,z in groups.items() if z}
 write('checks/reserve.json',dict(sha=decision,pins=used,rows=items,source=hfile(Path(__file__)),seed=20261221,summary=res))
 for k in res:print(k,*(res[k][p] for p in ['n','first','only_same','only_later','both_extra','neither','coverage_alt','coverage_next','ci','exact2']))
 print('all',canon(res['all']))

