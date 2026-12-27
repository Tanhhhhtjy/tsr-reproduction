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
def quant(n,win,loss):
 # enumerate discordant draws first, then number of favorable outcomes
 weight=Counter();zero=n-win-loss
 for count in range(n+1):
  left=math.comb(n,count)*zero**(n-count)
  for k in range(count+1):
   weight[k+k-count]+=left*math.comb(count,k)*win**k*loss**(count-k)
 assert sum(weight.values())==n**n
 bins=sorted(weight)
 cum=list(itertools.accumulate(weight[i]for i in bins))
 return [100*next(i for i,c in zip(bins,cum)if 40*c>=z*n**n)/n for z in (1,39)]
def verify():
 assert get('freeze.json')['sha256']==fp('protocol.json')=='56df676f61f6a37314a594734a5b1d01fb8ec639ed1667291cb77b0f515fa47c'
 for a,b in get('protocol.json')['pins'].items():assert fp(R.parents[1]/a)==b
 s=get('summary.json');assert fp('rows.json')==s['rows'] and fp('decisions.json')==s['decisions']
 assert fp('protocol.json')==s['protocol'] and not s['api'] and not s['training']
 ledger=get('resource-ledger.json')
 assert s['gpu_seconds']==sum(x['seconds'] for x in ledger['leases'])
 raw=[];measure=[]
 for k in ['M0','M1','Mf1']:
  z,q=numeric(k);raw.append(z);measure.append(q);print(q,flush=True)
 assert set(raw[0])==set(raw[1])==set(raw[2])
 r=get('rows.json');src=get(G/'rows.json');base=get(J/'rows.json')
 scores={};correct={};ncheck=0;selections=0
 for i,v in r.items():
  scores[i]=[]
  for code,arm in enumerate('BH'):
   for t in src[i][arm]:
    if t['reason']!='eligible' or t['score']!=5:continue
    key=(i,t['answer']);(a,k),(b,l),(c,n)=[item[key] for item in raw];assert n==k==l
    m={'history':b-a,'temporary':c-b,'reverse':a-b,'hist_avg':(b-a)/k,'more_likely':b/k,'long':t['L'],'short':-t['L']}
    row=v['slots'][len(scores[i])]
    assert row['answer']==key[1] and set(row['values'])==set(m) and max(abs(v-row['values'][k]) for k,v in m.items())<=1e-10 and row['mark']==t['votes']
    scores[i].append((arm,t,m))
  idx={name:min(range(len(scores[i])),key=lambda j:-scores[i][j][2][name]) for name in scores[i][0][2]}
  idx.update(B=0,H=next(j for j,z in enumerate(scores[i]) if z[0]=='H'))
  d={k:scores[i][j][1] for k,j in idx.items()};selections+=len(d)
  assert {k:x['answer']for k,x in d.items()}==v['pick']
  correct[i]={k:int(x['votes']=='YY') for k,x in d.items()}
 sets=dict(all=set(r),primary={i for i,p in r.items() if not p['early_match']},previous_overlap={i for i,p in r.items() if p['early_match']},without_cut={i for i,p in r.items() if not p['cut']})
 sets['clean_no_cut']=sets['primary']&sets['without_cut']
 totals=0;contrast_n=0;domains=0;criteria=[]
 for group,stats in s['groups'].items():
  ids=sets[group];N=len(ids);assert N==stats['n']
  assert stats['coverage']==sum(any(z[1]['votes']=='YY' for z in scores[i])for i in ids)
  assert abs(stats['uniform']-sum(sum(z[1]['votes']=='YY'for z in scores[i])/len(scores[i]) for i in ids))<1e-10
  for label,o in stats['picks'].items():
   n=sum(correct[i][label] for i in ids)
   assert n==o['hit'] and o['joint']==sum(correct[i][label] for i in ids if base[i]['votes'].get('R')=='NN')
   assert o['gap_recovered']==sum(correct[i][label]>correct[i]['B']for i in ids)
   assert o['incumbent_lost']==sum(correct[i][label]<correct[i]['B']for i in ids)
   assert o['B']==sum(r[i]['pick'][label]==r[i]['pick']['B'] for i in ids) and o['H']==sum(r[i]['pick'][label]==r[i]['pick']['H'] for i in ids)
   totals+=1
  for name,row in stats['pairs'].items():
   x,y=name.split('-');m=Counter(correct[i][x]-correct[i][y] for i in ids)
   g,l=m[1],m[-1];b=g+l
   assert [row[k] for k in ['gain','loss','n']]==[g,l,N]
   p=sum(math.comb(b,z) for z in range(b+1)if abs(2*z-b)>=abs(g-l))/2**b
   assert row['two_sided']==p and quant(N,g,l)==row['ci']
   contrast_n+=1
   if group=='primary' and name in ('history-B','history-H','history-more_likely'):criteria.append(p<=.05 and row['ci'][0]>0)
  for split,cell in stats['discrimination'].items():
   vals=defaultdict(list);valid=0
   for i in ids:
    vectors=defaultdict(list)
    for ta,tb in itertools.combinations(scores[i],2):
     t,u=sorted((ta,tb),key=lambda z:z[1]['votes'],reverse=True)
     if (t[1]['votes'],u[1]['votes'])!=('YY','NN'):continue
     eq=t[0]==u[0];d=t[1]['L']-u[1]['L'];stop=not any(j[1]['answer']==r[i]['selectedH'] for j in (t,u));small=abs(d)<=100
     if not {'all':True,'within_100':small,'same_source':eq,'same_source_within_100':small and eq,'no_H':stop,'no_H_near_same':stop and small and eq,'good_shorter':d<0,'good_longer':d>0}[split]:continue
     valid+=1
     for key in cell['means']:
      a,b=t[2][key],u[2][key]
      vectors[key].append(.5 if a==b else int(a>b))
    for key,x in vectors.items():vals[key].append(sum(x)/len(x))
   assert valid==cell['pairs']
   for key,x in vals.items():assert len(x)==cell['n'] and abs(sum(x)/len(x)-cell['means'][key])<1e-12
   domains+=1
 assert len(criteria)==3
 assert (all(criteria) and len(sets['primary'])>=100)==(s['route']=='HISTORY_DEVELOPMENT_SIGNAL_ONLY')
 rec=dict(passed=True,summary=fp('summary.json'),script=fp(__file__),raw=measure,policies_checked=selections,counts_checked=totals,intervals_checked=contrast_n,discrimination_strata_checked=domains,primary_criterion=all(criteria),api=0,training=0)
 save('checks/independent.json',rec);print('OK',selections,totals,contrast_n,domains)
if __name__=='__main__':verify()
