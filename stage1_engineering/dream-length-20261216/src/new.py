"""Frozen OASST1 archive only. Use matched questions as resampling units."""
from pathlib import Path
import json,numpy as np,collections,statistics as st
root=Path(__file__).resolve().parents[1]
F=root.parent/'dream-fresh-20261216/run'
def read(f):return json.loads(f.read_bytes())
def dump(name,x):(root/'checks'/name).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n')
metrics=['chars','tokens','over','usable','anyover','pass','first','matched']
def sample(rows):
 a,b=[np.array([[r[k][m]for m in metrics]for r in rows],dtype=np.float64)for k in 'hb']
 delta=b-a
 rng=np.random.default_rng(20261216)
 reps=np.zeros((20000,len(metrics)),dtype=np.float64)
 for kind in ['concept','plan','creative']:
  z=delta[[r['kind']==kind for r in rows]]
  if not len(z):continue
  for n in range(0,len(reps),500):
   reps[n:n+500]+=z[rng.integers(0,len(z),size=(500,len(z)))].sum(axis=1)
 lo,hi=np.quantile(reps/len(rows),[.025,.975],axis=0)
 sums={}
 for j,m in enumerate(metrics):
  x=delta[:,j]
  sums[m]=dict(M1=float(a[:,j].mean()),Mf1=float(b[:,j].mean()),delta=float(x.mean()),interval=[float(lo[j]),float(hi[j])],median_delta=float(np.median(x)),larger=int(sum(x>0)),smaller=int(sum(x<0)),same=int(sum(x==0)))
 return sums
def tab(rows,ci=True):
 t=lambda fn:sum(fn(v)for v in rows)
 d=dict(n=len(rows),same_slot_longer=t(lambda r:r['longer']),majority_longer=t(lambda r:r['longer']>=4),
        same_slot_more_tokens=t(lambda r:r['moretokens']),same_slot_equal=t(lambda r:r['equal']),
        from_legal_to_over=t(lambda r:r['over_new']),from_over_to_legal=t(lambda r:r['over_old']),
        both_over=t(lambda r:r['over_both']),both_legal_slots=t(lambda r:r['both_legal_slots']),
        both_legal_gap=t(lambda r:r['both_legal_delta'])/max(1,t(lambda r:r['both_legal_slots'])),
        available_gap_counts=dict(collections.Counter(r['b']['usable']-r['h']['usable'] for r in rows)))
 for k in 'hb':
  x=[r[k]for r in rows]
  d[k]=dict(over=sum(v['n_over'] for v in x),any_over=sum(v['anyover'] for v in x),usable=sum(v['usable'] for v in x),
         unmatched_first_hit=sum(v['pass']-v['matched'] for v in x),covered=sum(v['pass'] for v in x),matched=sum(v['matched']for v in x),first=sum(v['first']for v in x),
         no_coverage_with_over=sum(v['anyover'] and not v['pass'] for v in x),over_in_uncovered=sum(v['n_over']for v in x if not v['pass']))
 if ci:d['paired']=sample(rows)
 return d
def go():
 q=read(F/'questions-measured.json');a=read(F/'slots.json')
 assert len(q)==len({v['root']for v in q})==459 and len(a)==6720
 idx={(t['root'],t['arm'],t['slot']):t for t in a}
 assert len(idx)==len(a)
 rows=[]
 for i,v in enumerate(q):
  common=min(v['h']['available'],v['b']['available']);r=dict(row=i,kind=v['kind'],common=common)
  for k in 'hb':
   s=[idx[v['root'],k,t]for t in range(7)]
   assert all(t['end']=='stop' and (t['chars']>2500)==(t['excluded']=='overcap') for t in s)
   d=v[k];avail=sum(t['excluded']is None for t in s)
   cap=sum(t['chars']>2500 for t in s)
   assert sum(t['chars'] for t in s)==d['total_chars']and sum(t['tokens'] for t in s)==d['total_tokens']
   assert d['cap']==cap and d['available']==avail and 0<=d['read']<=avail
   if d['cover']:assert d['read']and d['example']['votes']==['Y','Y']
   else:assert d['read']==avail
   r[k]=dict(chars=d['total_chars']/7,tokens=d['total_tokens']/7,over=cap/7,n_over=cap,anyover=int(cap>0),usable=avail,first=int(d['choose']),matched=int(d['cover']and d['read']<=common),read=d['read'])
   r[k]['pass']=int(d['cover'])
  y=[(idx[v['root'],'h',t],idx[v['root'],'b',t]) for t in range(7)]
  both=[b['chars']-h['chars'] for h,b in y if h['excluded']==b['excluded']==None]
  r.update(longer=sum(b['chars']>h['chars'] for h,b in y),equal=sum(b['chars']==h['chars'] for h,b in y),moretokens=sum(b['tokens']>h['tokens']for h,b in y),
           over_new=sum(b['chars']>2500>=h['chars']for h,b in y),over_old=sum(h['chars']>2500>=b['chars']for h,b in y),over_both=sum(min(h['chars'],b['chars'])>2500 for h,b in y),
           both_legal_slots=len(both),both_legal_delta=sum(both))
  rows.append(r)
 out={k:tab([r for r in rows if k=='all' or r['kind']==k]) for k in ['all','concept','plan','creative']}
 for k,f in dict(both7=lambda r:r['common']==7,only_current=lambda r:r['h']['pass']>r['b']['pass'],only_temp=lambda r:r['b']['pass']>r['h']['pass'],both_fail=lambda r:not(r['h']['pass']or r['b']['pass']),fewer_b=lambda r:r['b']['usable']<r['h']['usable'],same_n=lambda r:r['b']['usable']==r['h']['usable'],more_b=lambda r:r['b']['usable']>r['h']['usable']).items():
  out[k]=tab([r for r in rows if f(r)],False)
 assert out['all']['h']['covered']==311 and out['all']['b']['covered']==290
 dump('new-rows.json',rows);dump('new.json',out)
 for k,x in out.items():
  print(k,x['n'],[(x[j]['over'],x[j]['any_over'],x[j]['covered'],x[j]['matched'])for j in 'hb'])
  if k=='all':
   for name in ['chars','tokens','over','usable']:print(name,x['paired'][name])
   print(x['majority_longer'],x['both_legal_slots'],x['both_legal_gap'])
if __name__=='__main__':go()
