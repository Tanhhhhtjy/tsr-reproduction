"""Independent reconstruction of the phases from lower-resolution receipts and spot full scores.
No model load. Independent of selection, orientation, statistics and primary reader."""
from collections import Counter,defaultdict
from pathlib import Path
import math,json,numpy as np,hashlib,itertools,statistics,sys
R=Path(__file__).resolve().parents[1]
G=R.parent/'dream-supply-20261216';J=R.parent/'dream-disagreement-20261216'
get=lambda f:json.loads((R/f).read_bytes())
fp=lambda f:hashlib.sha256((R/f).read_bytes()).hexdigest()
def save(f,d):
 f=R/f
 if f.exists():assert get(f)==d
 else:f.write_text(json.dumps(d,sort_keys=True,indent=1)+'\n')
def numeric(model):
 runs=get('resource-ledger.json')['leases'];sealed=[a for a in runs if a.get('status')=='SEALED' and a['arm']==model];assert len(sealed)==1
 sig=sealed[0];p=R/'raw'/(model+'.json');x=get(p)
 assert x['lease']==sig['lease'] and sig['rc']==0 and not sig['foreign_before']
 assert sig['uuid']==x['uuid'] and sig['sha256']==fp(p)
 assert sig['worker_sha']==fp('src/worker_p1.py') and sig['driver_sha']==fp('src/drive_p1.py') and x['protocol']==fp('protocol.json')
 assert all(x['controls'][k] for k in ['repeat','future_not_visible','position_shift_detected'])
 layouts=get('inputs/layouts.json');nalt=0;rounding=0.;hit={};atol=0.;drift=0.;nums=0
 for summary in x['rows']:
  i=summary['id'];path=R/'raw'/model/(i+'.npz')
  assert fp(path)==summary['archive']
  with np.load(path,allow_pickle=False) as dat:
   w=dat['witness'];logs=dat['log']
  arr=layouts[i]['candidates']
  assert w.shape==(len(arr),128256) and w.dtype==np.uint16
  assert logs.shape==(summary['scored'],4) and logs.dtype==np.float32 and np.isfinite(logs).all()
  assert np.all(logs[:,0]<=logs[:,3]) and np.max(logs[:,2])<=0
  l=logs.astype(float)
  residual=float(np.max(np.abs(l[:,0]-l[:,1]-l[:,2])));drift=max(drift,residual)
  assert residual<5e-5
  pos=0
  for j,(block,c) in enumerate(zip(summary['answers'],arr,strict=True)):
   key=(i,c['answer']);ids=c['suffix'];n=len(ids)
   assert block['answer']==key[1] and block['n']==n and key not in hit
   val=math.fsum(l[pos:pos+n,2])
   exact=np.add.reduce(l[pos:pos+n,2]);assert exact==block['logp'] and abs(val-exact)<1e-10
   nalt+=int(val!=exact);rounding=max(rounding,abs(val-exact))
   wl=(w[j].astype(np.uint32)<<16).view('f').astype(float)
   mark=l[pos+n//2];token=ids[n//2]
   assert mark[0]==wl[token] and mark[3]==wl.max()
   full=wl.max()+math.log(math.fsum(np.exp(wl-wl.max())))
   atol=max(atol,abs(full-mark[1]),abs(wl[token]-full-mark[2]))
   hit[key]=(val,n);pos+=n
  assert pos==len(l);nums+=pos
 assert atol<5e-5 and nums==x['total'] and set(layouts)==set(k[0] for k in hit)
 return hit,dict(pos=nums,vocabulary_witness=len(hit),estimated_error_max=atol,tgt_check_max=drift,model=model,n_fsum_changed=nalt,max_fsum_delta=rounding,raw=fp(p),lease=sig['lease'])
from scipy.stats import binomtest
O=R.parent/'dream-opportunity-20261216';L=R.parent/'dream-history-read-20261216'
def verify_effect(a,h,r):
 n=len(h);g=(h>r);m=int(g.sum())
 assert a['n']==n==a['improved']+a['not_improved'] and a['improved']==m
 counts={'H':int(np.count_nonzero(g & ((h+r)>0))),'R':int(np.count_nonzero(g & ((h+r)<0)))}
 assert a['equal']==m-sum(counts.values())
 for tag,k in counts.items():
  z=a[tag];assert z['count']==k
  if m:
   ci=binomtest(k,m).proportion_ci(.95)
   assert np.allclose(ci,z['ci'],atol=1e-11,rtol=0)
   assert z['dominant']==bool(k*2>n and ci.low>.5)
def main():
 assert fp('protocol.json')==get('freeze.json')['sha256']=='0701888b7c8b79062ef670cf7c582e5dd7c07d0f5b4421bcba5b8608ad8f3240'
 for f,v in get('protocol.json')['pins'].items():assert fp(R.parents[1]/f)==v
 a,a0=numeric('M1');b,b0=numeric('Mf1')
 assert set(a)==set(b) and len(a)==len(b)==278
 z=get('summary.json')
 assert fp('rows.json')==z['rows'] and fp('checks/shift-locked.json')==z['sealed']
 assert fp('shifts.json')==get('checks/shift-locked.json')['shifts']
 assert z['gpu_seconds']==sum(l['seconds']for l in get('resource-ledger.json')['leases'])
 u=get('rows.json');m=get('inputs/mapping.json');v=get(O/'rows.json');orig=get(J/'rows.json')
 by=defaultdict(list)
 for role in ['M1','Mf1']:
  dd=get(L/'raw'/(role+'.json'))
  by[role]={(q['id'],s['answer']):s['logp'] for q in dd['rows']for s in q['answers']}
 assert set(u)==set(m)==set(i for i,t in v.items()if 'HR'in t['directions'])
 groups=defaultdict(list)
 for i,o in m.items():
  r=u[i];h,neg=(b[i,o[k]][0]-a[i,o[k]][0] for k in ('H','R'))
  assert max(abs(h-r['H']),abs(neg-r['R']),abs(h-neg-r['margin']))<1e-10
  assert r['old_H']==by['Mf1'][i,o['H']]-by['M1'][i,o['H']]
  assert r['classification']==('none' if neg>=h else 'R' if h+neg<0 else 'H' if h+neg>0 else 'equal')
  t=v[i]['directions']['HR']
  k='R' if all(x in [-1,-2]for x in t)else 'H' if all(x in [1,2]for x in t)else 'other'
  assert k==r['pair']
  assert orig[i]['negative_source']==o['source']
  hm=orig[i]['votes']['H'];rm=orig[i]['votes']['R'];assert (hm,rm)==(r['hm'],r['rm'])
  bins={'all':True,'source_M0':o['source']=='M0','source_M1':o['source']=='Mi','clean':(not o['early'] and not o['prompt_cut'] and not o['answer_cut']),'no_overlap':not o['early'],'within100':abs(o['H_length']-o['R_length'])<101,'cap2500':o['H_length']<=2500 and o['R_length']<=2500,'H_wins':k=='H','R_wins':k=='R','other':k=='other','H_yes':hm=='YY','H_no':hm=='NN','R_yes':rm=='YY','R_no':rm=='NN','reverse_clear':t==[-2,-2],'reverse_valid_negative':k=='R' and rm=='YY','reverse_rejected_chosen':k=='R' and hm=='NN'}
  for key,y in bins.items():
   if y:groups[key].append([h,neg,h/o['Hn'],neg/o['Rn'],r['old_H']])
 for k,tab in z['groups'].items():
  data=groups[k];assert len(data)==tab['n']
  if not data:continue
  h,r,x,y,old=np.array(data).T
  verify_effect(tab['base'],h,r)
  assert tab['non_growing_H_with_gain']==int(((h>r)&(h<=0)).sum())
  assert tab['opposite']==int((h<r).sum()) and tab['higher_H']==int((h>0).sum()) and tab['lower_R']==int((r<0).sum())
  for name,w in dict(H=h,R=r,D=h-r,H_avg=x,R_avg=y,loss=np.logaddexp(0,(-h+r)*.1)).items():
   q=tab['values'][name];assert np.allclose([q[t] for t in ['mean','median','min','max']],[w.mean(),np.median(w),min(w),max(w)],rtol=0,atol=1e-9)
  if k=='all':
   verify_effect(tab['normalized'],x,y);verify_effect(tab['shape'],old,r)
   for role,f in [('H',h+r>0),('R',h+r<0)]:
    sub=tab['drop_tail'][role];worst=np.flatnonzero((h>r)&f)[:29]
    assert sub['remove']==len(worst) and sub['n']==len(h)-len(worst)
    t,q=np.delete(h,worst),np.delete(r,worst)
    g=int(sum(t>q));n=int(np.count_nonzero((t>q)&np.delete(f,worst)))
    assert n==sub['count'] and bool(g>0 and binomtest(n,g).proportion_ci().low>.5 and n>len(t)/2)==sub['dominant']
    if tab['base'][role]['dominant']:assert z['route']=={'H':'CHOSEN_SIDE_DOMINANT','R':'REJECTED_SIDE_DOMINANT'}[role]
   if not any(tab['base'][k]['dominant']for k in ['H','R']):assert z['route']=='NO_MAJORITY'
 receipt=dict(passed=True,script=fp(__file__),raw=[a0,b0],summary=fp('summary.json'),cases=len(u),layers=len(z['groups']),training=0,api=0)
 save('checks/independent.json',receipt)
 print('verified',receipt['cases'],receipt['layers'])
if __name__=='__main__':main()
