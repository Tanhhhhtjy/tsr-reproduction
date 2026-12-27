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
U=R.parent/'dream-signed-20261215'
def power(poly,n):
 out=[1]
 for i in range(n):out=np.convolve(np.array(out,dtype=object),np.array(poly,dtype=object)).tolist()
 return out
def dist(deltas,d):
 n=len(deltas);s=[];p=[1];hist=[0]*(2*d+1)
 for x in deltas:
  hist[d+x]+=1
  if x:
   k=[1]+[0]*(abs(x)*2-1)+[1];p=np.convolve(np.array(p,dtype=object),np.array(k,dtype=object)).tolist()
 z=power(hist,n)
 assert sum(z)==n**n
 pi=sum(c for j,c in enumerate(p)if abs(j-len(p)//2)>=abs(sum(deltas)))/sum(p)
 ci=[100*(next(j for j,x in enumerate(itertools.accumulate(z)) if x*40>=r*n**n)-d*n)/(d*n) for r in (1,39)]
 return ci,pi
def main():
 assert fp('protocol.json')==get('freeze.json')['sha256']=='6e094dadcb3b9b5ae52acfd12c230ef2dde1fb37d84339788a7c463b87fafc88'
 for k,h in get('protocol.json')['pins'].items():assert fp(R.parents[1]/k)==h
 s=get('summary.json');charges=get('resource-ledger.json')
 assert s['gpu_seconds']==sum(x['seconds'] for x in charges['leases']) and not s['api'] and not s['training']
 scores,post=numeric('M1')
 assert post['pos']==225019 and post['vocabulary_witness']==681
 assert fp('decisions.json')==s['decisions'] and fp('rows.json')==s['rows']
 rows=get('rows.json');js=get(J/'rows.json');raw=get('inputs/mapping.json')
 old=get('decisions.json');human=get(U/'run/details.json')
 source=defaultdict(list);seen=0;unique=0
 for i,t in rows.items():
  for arm,d in t.items():
   if arm=='pair':
    assert [t['name']for t in d['slots']]==['B','H']
   if arm not in ('archive','pair'):
    chosen=sorted([r for r in human if r['arm']==arm and r['id']==raw[i]['canonical']and r['eligible'] and r['judge']==5],key=lambda z:z['slot'])
    assert [z['ref'] for z in chosen]==[t['name'] for t in d['slots']]
   for j,c in enumerate(d['slots']):
    val,n=scores[i,c['answer']];v=val/n
    assert abs(c['prob']-v)<1e-11 and c['L']>0
    if arm in ('pair','archive'):assert js[i]['votes'][c['name']]==c['y']
    else:assert c['y']==chosen[j]['vote_a']+chosen[j]['vote_b']
    if arm!='pair':unique+=1
    assert {k:x for k,x in c.items() if k!='y'}==old[i][arm]['slots'][j]
   opts=d['slots'];N=len(opts)
   idx=dict(original=0 if N else None,mean=min(range(N),key=lambda j:-scores[i,opts[j]['answer']][0]/scores[i,opts[j]['answer']][1],default=None),short=min(range(N),key=lambda j:opts[j]['L'],default=None))
   assert idx==d['pick']==old[i][arm]['pick'];seen+=3
   source[i].append((arm,opts,idx))
 assert unique==len(scores)
 primary=[];terms=0
 for study,tab in [('summary',s['summary']),('secondary',s['secondary'])]:
  for name,z in tab.items():
   arms={'old_clean':['archive'],'archive':['archive'],'two':['pair'],'public':['base','forward','reverse'],'public_clean':['base','forward','reverse']}.get(name,[name])
   delta=defaultdict(list);dis=defaultdict(list);sel=defaultdict(list);oracle=[];unif=[];char=defaultdict(list)
   for i,groups in source.items():
    if name.endswith('clean') and (raw[i]['trim'] or raw[i]['early']):continue
    use=[g for g in groups if g[0] in arms]
    if not use:continue
    count=Counter();eq=defaultdict(list)
    for arm,opts,idx in use:
     good=sum(t['y']=='YY'for t in opts);oracle.append(good>0);count['oracle']+=good>0
     unif.append(good/max(len(opts),1))
     for method,k in idx.items():
      nxt=opts[k]['y'] if k!=None else ''
      sel[method].append(nxt);count[method]+=int(nxt=='YY')
      if k is not None:char[method].append(opts[k]['L'])
     for a,b in itertools.combinations(opts,2):
      if {a['y'],b['y']}!={'YY','NN'}:continue
      v,w=sorted([a,b],key=lambda r:r['y'],reverse=True)
      hit=lambda m:(m>0)+.5*(m==0)
      h=[hit(v['prob']-w['prob']),hit(w['L']-v['L'])]
      eq['all'].append(h)
      if abs(v['L']-w['L'])<=100:eq['near'].append(h)
    for label,vec in eq.items():dis[label].append((len(vec),np.mean(vec,axis=0)))
    for k in ('short','original'):
     delta[k].append(count['mean']-count[k]);delta['oracle'+k].append(count['oracle']-count[k])
   assert len(oracle)==z['attempts'] and sum(oracle)==z['oracle'] and math.isclose(sum(unif),z['uniform'])
   assert len(dis)==len(z['discrimination'])
   for key,records in dis.items():
    sub=z['discrimination'][key];assert len(records)==sub['questions'] and sum(v[0] for v in records)==sub['comparisons']
    assert np.allclose(np.mean([v[1]for v in records],axis=0),[sub['mean'],sub['short']],atol=1e-12,rtol=0)
   for k,r in sel.items():
    q=z['selection'][k];assert q['yes']==r.count('YY') and q['no']==r.count('NN') and q['empty']==r.count('') and q['mean_chars']==statistics.mean(char[k])
   for k in ('original','short'):
    x=z['contrast'][k];ds=delta[k]
    assert x['gain']==sum(a=='YY' and b!='YY' for a,b in zip(sel['mean'],sel[k]))
    assert x['loss']==sum(a!='YY' and b=='YY' for a,b in zip(sel['mean'],sel[k]))
    ci,p=dist(ds,len(arms));assert ci==x['ci'] and p==x['p'] and x['net']==sum(ds)
    assert x['min_p_at_oracle']==dist(delta['oracle'+k],len(arms))[1]
    if study=='summary':primary.append(ci[0]>0 and p<=.05)
    terms+=1
 assert len(primary)==4 and (all(primary))==(s['route']=='CONSISTENT_DEVELOPMENT_SIGNAL')
 out=dict(passed=True,summary=fp('summary.json'),raw=post,script=fp(__file__),contrast_n=terms,choices=seen,primary=primary)
 save('checks/independent.json',out);print('recomputed',seen,terms,primary)
if __name__=='__main__':main()
