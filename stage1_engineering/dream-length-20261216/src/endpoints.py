"""At the same observed answer boundary, compare the probability of first EOS."""
from pathlib import Path
import json,math,statistics as st,collections,numpy as np
root=Path(__file__).resolve().parents[1]
D,L,O=(root.parent/('dream-'+n+'-20261216')for n in ('pair-shift','history-read','opportunity'))
def read(f):return json.loads(f.read_bytes())
def dump(name,x):(root/'checks'/name).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n')
def bound(F,i,lay,ix):
 ss=lay['candidates']
 ids=ss[ix]['suffix']
 assert ids[-3:]==[128001,198,128001] and 128001 not in ids[:-3]
 k=sum(len(s['suffix']) for s in ss[:ix+1])-3
 logs=[]
 for model in ['M1','Mf1']:
  with np.load(F/'raw'/model/(i+'.npz'),allow_pickle=False) as a:
   z=a['log']
  assert z.shape==(sum(len(s['suffix']) for s in ss),4)
  assert np.isfinite(z).all() and abs(z[k,0]-z[k,1]-z[k,2])<.00005
  logs.append(float(z[k,2]))
 p=[math.exp(w) for w in logs]
 assert all(0<=v<=1.00001 for v in p)
 return dict(positions=k,before=p[0],after=p[1],delta=p[1]-p[0],log_delta=logs[1]-logs[0],length=len(ids),item=ix)
def tab(s):
 avg=st.fmean
 if not s:return dict(n=0)
 return dict(n=len(s),before=avg(v['before']for v in s),after=avg(v['after']for v in s),delta=avg(v['delta']for v in s),median=st.median(v['delta']for v in s),log_delta=avg(v['log_delta']for v in s),log_median=st.median(v['log_delta']for v in s),lower=sum(v['delta']<0 for v in s),higher=sum(v['delta']>0 for v in s))
def overall(rows):
 x={'n':len(rows)}
 if not rows:return x
 for k in ['H','R','peer','H_large']:x[k]=tab([v[k]for v in rows if k in v])
 x['H_R_log_gap']=x['H']['log_delta']-x['R']['log_delta']
 x['pair_votes']=dict(collections.Counter(v['pair']for v in rows))
 x['H_pass']=sum(v['hm']=='YY' for v in rows)
 x['R_pass']=sum(v['rm']=='YY' for v in rows)
 x['both_rejected']=sum('NN'==v['hm']==v['rm']for v in rows)
 x['H_wins_pass']=sum(v['hm']=='YY' and v['pair']=='H'for v in rows)
 x['H_wins_rejected']=sum(v['hm']=='NN' and v['pair']=='H'for v in rows)
 x['prefer_longer']=sum((v['d']>0 and v['pair']=='H')or(v['d']<0 and v['pair']=='R')for v in rows)
 x['H_R_delta']=st.fmean(v['margin'] for v in rows)
 x['H_R_delta_positive']=sum(v['margin']>0 for v in rows)
 return x
def go():
 a=read(D/'rows.json');m=read(D/'inputs/mapping.json');b=read(L/'rows.json');v=read(O/'rows.json')
 sc=read(D/'checks/sensitivity-rows.json')
 ld,ll=[read(x/'inputs/layouts.json')for x in [D,L]]
 pairs=read(root/'checks/pairs.json');results=[]
 assert set(a)==set(m)==set(sc)==set(ld) and len(m)==139
 for i,r in a.items():
  idx=m[i]['raw_index_zero_based'];t=pairs[idx]
  assert t['old']and r['H_length']==t['h'] and r['R_length']==t['r']
  hr=v[i]['directions']['HR']
  az='H' if all(x in (1,2) for x in hr) else 'R' if all(x in (-1,-2) for x in hr) else 'other'
  assert r['pair']==az and len(hr)==2
  row=dict(j=idx,archive_id=i,d=t['d'],pair=az,hm=r['hm'],rm=r['rm'],margin=r['margin'],source=t['s'])
  assert ld[i]['prefix']==ll[i]['prefix']
  for ix,k in enumerate('HR'):
   sub=ld[i]['candidates'][ix];assert sub['answer']==m[i][k]
   row[k]=bound(D,i,ld[i],ix)
   assert abs(row[k]['log_delta']-sc[i][k]['first_eos'])<1e-6
  cand=ll[i]['candidates']
  hi=next(j for j,s in enumerate(cand) if s['answer']==m[i]['H'])
  assert cand[hi]['suffix']==ld[i]['candidates'][0]['suffix']
  row['H_large']=bound(L,i,ll[i],hi)
  others={}
  for s in b[i]['slots']:
   if s['a']=='H' and not s['seen_positive'] and not s['seen_negative']:others.setdefault(s['answer'],s)
  if others:
   p=min(others.values(),key=lambda z:(abs(z['n']-m[i]['Hn']),z['slot']))
   assert p['answer']==sc[i]['match']['H']['peer'] and p['answer']not in (m[i]['H'],m[i]['R'])
   j=next(j for j,s in enumerate(cand) if s['answer']==p['answer'])
   row['peer']=bound(L,i,ll[i],j)
   row['peer_distance']=abs(row['peer']['length']-row['H']['length'])
  results.append(row)
 z=results
 cuts=dict(all=z,long=[r for r in z if r['d']>100],near=[r for r in z if abs(r['d'])<=100],short=[r for r in z if r['d']< -100],Hlonger=[r for r in z if r['d']>0],Rlonger=[r for r in z if r['d']<0],current=[r for r in z if r['source']=='Mi'],past=[r for r in z if r['source']=='M0'],matched=[r for r in z if 'peer'in r])
 ans={k:overall(v)for k,v in cuts.items()}
 ans['peer_distance_median']=st.median(r['peer_distance']for r in cuts['matched'])
 ans['shape']=dict(delta_max_abs=max(abs(t['H_large']['delta']-t['H']['delta'])for t in z),same_sign=sum(np.sign(t['H_large']['delta'])==np.sign(t['H']['delta'])for t in z).item())
 dump('endpoint-rows.json',z);dump('endpoints.json',ans)
 for k in ['H','R','peer','H_large']:print(k,{s:round(v,5)for s,v in ans['all'][k].items()})
 for k in cuts:
  m=ans[k];print(k,m['n'],m['pair_votes'],m['prefer_longer'],m['H_pass'],m['R_pass'],m['both_rejected'],m['H_wins_pass'],m['H_wins_rejected'])
if __name__=='__main__':go()
