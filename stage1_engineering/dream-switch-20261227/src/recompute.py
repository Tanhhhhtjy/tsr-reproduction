"""Second implementation. Raw FP32 scores and original controls only, then verify sealed outputs."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,itertools,json,os,math,sys
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
import numpy as np
from scipy.special import logsumexp
from tokenizers import Tokenizer
D=Path(__file__).resolve().parents[1]
Z=D.parent/'dream-split-20261224'
M=D.parent/'judge-stage1-20261119/rebuild/run/models'
def read(p):return json.loads((D/p).read_bytes())
def H(p):return hashlib.sha256((D/p).read_bytes()).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
pin='ab406607cd18e817654b82231a2b2a6946a251f22d93daa24e02d7c71203e9a6'
def open_all():
 assert H('protocol.json')==read('freeze.json')['sha256']==pin
 spec=read('protocol.json')
 for f,d in spec['binding'].items():assert H(f)==d
 assert H(Z/'SHA256SUMS')=='ea89e645173ec632da4bccf4a280e4b00ee65d7a713d363055f503543f5dd5ef'
 for row in (Z/'SHA256SUMS').read_text().splitlines():
  if row[66:].lstrip('./') in ('inputs/jobs.json','private/cross.json','inputs/template.json'):assert H(Z/row[66:])==row[:64]
 closed=read('raw/closed.json')
 assert closed['protocol']==pin and len(closed['keys'])==51
 assert all(H('raw/'+f)==v for f,v in closed['keys'].items())
 jobs=read('inputs/jobs.json')
 assert all(hashlib.sha256(canon(seq)).hexdigest()==h for h,seq in jobs.items())
 bo=read('inputs/batches.json')
 actual={};log={};top={};node_count=0;ordinary=0
 for i,arm in enumerate(['M1','Mf1','M0']):
  check=0;out={};ties=0;err=[];norms=[]
  for j,ids in enumerate(bo):
   assert len(ids)==48
   leaf={};rows=[]
   for uid in ids:
    v=jobs[uid]
    for k in range(1,len(v)+1):leaf.setdefault(tuple(v[:k]),len(leaf))
    rows.append(leaf[tuple(v)])
   xs=[p[-1]for p in leaf];ps=[len(p)-1 for p in leaf]
   mask=np.zeros((len(xs),len(xs)),dtype=np.uint8)
   for p,it in leaf.items():mask[it,[leaf[p[:h]]for h in range(1,len(p)+1)]]=1
   meta=read(f'raw/{arm}-{j}.json');node_count+=len(leaf)
   assert meta['cells']==len(xs) and meta['keys']==ids and (meta['model'],meta['block'])==(arm,j)
   assert meta['layout_hash']==hashlib.sha256(canon([xs,ps,rows])+mask.tobytes()).hexdigest()
   assert H(f'raw/{arm}-{j}.npy')==meta['vocab'] and H(f'raw/{arm}-{j}.json')==closed['blocks'][f'{arm}-{j}.json']
   values=np.load(D/f'raw/{arm}-{j}.npy',allow_pickle=False)
   assert values.shape==(48,128256) and np.isfinite(values).all() and values.dtype==np.float32
   for k,v in zip(ids,values):
    assert k not in out
    logp=v.astype('float64')-logsumexp(v.astype('float64'))
    norms.append(abs(np.exp(logp).sum()-1))
    ties+=int((v==v.max()).sum()>1)
    out[k]=logp
   t=meta['witness']
   if t:
    u=np.load(D/f'raw/{arm}-check.npy',allow_pickle=False)
    assert u.shape==(2,128256) and H(f'raw/{arm}-check.npy')==t['original']
    check+=1;ordinary+=len(jobs[t['path'][1]])
    for r,h in enumerate(t['path']):
     diff=np.max(np.abs(values[ids.index(h)]-u[r]))
     assert diff<=.005 and u[r].argmax()==out[h].argmax()
     err.append(float(diff))
    assert err==t['max_diff'] and jobs[t['path'][0]]==jobs[t['path'][1]][:t['positions'][0]+1]
  assert check==1 and len(out)==384 and max(norms)<1e-12
  log['BTO'[i]]=dict(ties=ties,diff=err,max_shift=max(norms),rows=len(out))
  actual['BTO'[i]]=out
 assert node_count==19554 and ordinary==580
 return jobs,actual,log
def rank(d,u,high):
 # Sum over possible sets of the seven emitted values by a finite-state recursion.
 res={frozenset():1.}
 for _ in range(7):
  nd=defaultdict(float)
  for prev,p in res.items():
   for k,v in d.items():nd[prev|{k}]+=p*v
  res=nd
 order=sorted(d,key=lambda k:((-u[k]if high else u[k]),k))
 chosen=Counter()
 for s,p in res.items():chosen[min(s,key=order.index)]+=p
 return chosen,res
def mirrored(k,z,h2,tok,names,X,Y):
 # Mirror values are sorted by physical label IDs. Use the independent labels from the old file.
 first,second=z['order'];qa,qb=h2['truth'][first],h2['truth'][second]
 def tid(field,v):
  raw=v if field=='Count'else ' '+v
  out=tok.encode(raw,add_special_tokens=False).ids
  assert len(out)==1
  return out[0]
 ords=[]
 for field,truth in zip((first,second),(qa,qb)):
  vals={v[field]for v in z['candidates']}
  foil,=vals-{truth}
  ords.append((tid(field,truth),tid(field,foil)))
 (i0,i1),(j0,j1)=ords
 keys=list(itertools.product((i0,i1),(j0,j1)))
 hdr='Count = ' if first=='Count'else 'Color ='
 tail='\n'+('Count = 'if second=='Count'else 'Color =')
 initial=names['old'][k]['ids']+tok.encode(hdr,add_special_tokens=False).ids
 seq0=names['inv'][tuple(initial)]
 seq={t:names['inv'][tuple(initial+[t]+tok.encode(tail,add_special_tokens=False).ids)] for t in (i0,i1)}
 colors=[w for w in names['colors'] if (' '+w+'.' in h2['lines']['Color'] or ' '+w+',' in h2['lines']['Color'])]
 assert len(colors)==4
 allowed={'Color':[tid('Color',c)for c in colors],'Count':names['numerals']}
 dom1,dom2=allowed[first],allowed[second]
 single={}
 for lab,data in X.items():
  metrics=[]
  for id0,val,alt,dom in [(seq0,i0,i1,dom1),(seq[i0],j0,j1,dom2),(seq[i1],j0,j1,dom2)]:
   logp=data[id0];good=math.exp(logp[val]);bad=math.exp(logp[alt]);legal=math.fsum(np.exp(logp[dom]))
   m=dict(p=good,alt=bad,legal=legal,correct_among_legal=good/legal,q=good/(good+bad),best=int(val==np.argmax(logp)),tie=int(np.count_nonzero(logp==logp.max())>1),
    rank=1+int((logp>logp[val]).sum()),answer=val,foil=alt)
   metrics.append(m)
  single[lab]=metrics
 out={};pr={};tw={}
 for arm in ['BB','BT','TB','TT','OO']:
  u=X[arm[0]][seq0];v={i:X[arm[1]][seq[i]] for i in (i0,i1)}
  prob={m:math.exp(u[m[0]]+v[m[0]][m[1]])for m in keys}
  dhold={m:math.exp(u[m[0]]-logsumexp(u[[i0,i1]])+v[m[0]][m[1]]-logsumexp(v[m[0]][[j0,j1]]))for m in keys}
  assert abs(sum(dhold.values())-1)<2e-14
  pr[arm]=list(prob.values());tw[arm]=list(dhold.values())
  full=pr[arm][0];st=single[arm[0]][0];en,wr=single[arm[1]][1:]
  out[arm]=dict(full=full,first=st['p'],later=en['p'],first_legal=st['legal'],later_legal=en['legal'],
     first_normal=st['correct_among_legal'],later_normal=en['correct_among_legal'],normal=full/st['legal']/en['legal'],
     masked=dhold[i0,j0],later_given_wrong=wr['p'],cost_of_wrong=en['p']-wr['p'],wrong_hurts=int(en['p']>wr['p']),
     covered_mass=sum(prob.values()),wrong1=prob[i1,j0]+prob[i0,j1],foil_only=prob[i1,j1],
     both_single=st['best']*en['best'],first_best=st['best'],later_best=en['best'],wrong_best=wr['best'],
     seven=1-(1-full)**7,wrong1_seven=1-(1-prob[i1,j0]-prob[i0,j1])**7)
 policy={}
 u=dict(zip(keys,pr['BB']))
 for beta,gamma in itertools.product(['BB','BT','TB','TT'],['BB','OO']):
  ch,A=rank(dict(zip(keys,tw[beta])),u,True);rej,B=rank(dict(zip(keys,tw[gamma])),u,False)
  t=Counter()
  goal=(i0,j0);mid={(i1,j0),(i0,j1)}
  for c,p in ch.items():
   for y,q in rej.items():
    a=p*q
    t['correct_chosen']+=(c==goal)*a;t['wrong1_chosen']+=(y in mid)*a
    t['correct_rejected']+=(y==goal)*a;t['wrong2_chosen']+=(y==(i1,j1))*a
    if u[c]>u[y]:
     t['any_strict']+=a;t['opposite']+=(y==goal)*a
     t['correct_wrong1']+=(c==goal and y in mid)*a
     t['correct_wrong2']+=(c==goal and y==(i1,j1))*a
  t['correct_available']=sum(v for g,v in A.items()if goal in g)
  t['wrong1_available']=sum(v for g,v in B.items()if g&mid)
  t['both_available']=t['correct_available']*t['wrong1_available']
  t['tie_any']=int(len(set(u.values()))<4)
  policy[beta+'/'+gamma]={v:t[v] for v in ('correct_chosen','wrong1_chosen','correct_rejected','wrong2_chosen','any_strict','opposite','correct_wrong1','correct_wrong2','correct_available','wrong1_available','both_available','tie_any')}
 a,b,c,d=[pr[s][0]for s in ('BB','TB','BT','TT')]
 return dict(source=z['source'],op=z['op'],rule=z['rule'],leading=first,state=single,paths=pr,conditional=tw,methods=out,choice=policy,
   effect=dict(first=((b-a)+(d-c))/2,later=((c-a)+(d-b))/2,whole=d-a,interaction=(d-c)-(b-a)))
def close(x,y):
 if isinstance(x,dict):
  assert sorted(x)==sorted(y),(x.keys(),y.keys())
  return max((close(x[k],y[k])for k in x),default=0)
 if isinstance(x,(tuple,list)):
  assert len(x)==len(y)
  return max(close(r,s)for r,s in zip(x,y))
 if isinstance(x,str) or type(x)==int:assert x==y,(x,y);return 0
 assert abs(float(x)-y)<1e-11,(x,y)
 return abs(float(x)-y)
def check_summaries(rows,ref):
 count=0;maxgap=0.
 for label,g in ref['stats'].items():
  f=[v for v in rows.values()if label in ('all','op_'+v['op'],'rule_'+v['rule'],'leading_'+v['leading'],v['op']+'_'+v['rule'],v['op']+'_'+v['rule']+'_'+v['leading'])]
  assert g['n']==len(f)==4*g['sources']
  assert g['source_cov']==dict(Counter(x['source']for x in f))
  for v,by in g['methods'].items():
   each=Counter(t['source']for t in f if t['methods'][v]['both_single'])
   assert by['correct_4']==sum(n==4 for n in each.values()) and by['correct_0']==len(f)//4-len(each) and by['total_correct']==sum(each.values())
  for key in ('methods','choice','effect'):
   for t,val in g[key].items():
    for k,mean in (val.items()if isinstance(val,dict)else [(None,val)]):
     if k in ('correct_4','correct_0','total_correct'):continue
     rr=[v[key][t]if k is None else v[key][t][k] for v in f]
     maxgap=max(maxgap,close(float(np.mean(rr)),mean));count+=1
 return count,maxgap
def check_reps(rows):
 g=defaultdict(lambda:defaultdict(list))
 dif=['TT-BB','BT-BB','BT-TT','TB-BB','TB-TT']
 for r in rows.values():
  v=r['methods'];g[r['op']+r['rule']][r['source']].append([v[k[:2]]['full']-v[k[3:]]['full'] for k in dif])
 x=np.array([[np.average(g[u][i],axis=0)for i in sorted(g[u])]for u in sorted(g)])
 assert x.shape==(4,8,5)
 boot=np.random.Generator(np.random.PCG64(20261227));z=np.zeros((100000,5))
 for p in range(0,100000,5000):
  yy=boot.integers(8,size=(5000,32))
  for j in range(4):
   block=yy[:,8*j:8*(j+1)]
   z[p:p+5000]+=np.stack([(block==l).sum(axis=1)for l in range(8)],1)@x[j]/32
 z.sort(axis=0)
 lo=z[499]*.005+z[500]*.995
 hi=z[99499]*.995+z[99500]*.005
 return {k:dict(mean=float(np.mean(x[:,:,i])),lo=float(lo[i]),hi=float(hi[i]),up=int((x[:,:,i]>0).sum()),down=int((x[:,:,i]<0).sum()))for i,k in enumerate(dif)}
def main():
 jobs,X,log=open_all()
 tok=Tokenizer.from_file(str(M/'Mf1/tokenizer.json'))
 names=dict(inv={tuple(v):k for k,v in jobs.items()},old=read(Z/'inputs/jobs.json'),colors='green white pink gray blue gold black brown'.split(),
        numerals=[tok.encode(str(i),add_special_tokens=False).ids[0]for i in range(1000)])
 y={}
 for z in read(Z/'private/cross.json'):
  for d in z['worlds']:
   q=d['combined'];y[q]=mirrored(q,z,d,tok,names,X,None)
 assert len(y)==128
 ci=check_reps(y)
 table=read('checks/units.json');summary=read('summary.json')
 assert H('raw/closed.json')==summary['sealed']==table['sealed']
 assert H('checks/units.json')==summary['units']
 assert H('src/report_values.py')==summary['source']==table['source']
 a=close(y,table['units']);b=close(ci,summary['contrast'])
 c,d=check_summaries(y,summary)
 opt=[k for k in ('BT','TB')if ci[k+'-BB']['lo']>0 and ci[k+'-TT']['lo']>0]
 assert opt==summary['winners'] and summary['mode']==('ONLY_REVIEW_ON_OTHER_TASKS' if opt else 'NO_DOMINANT_SWITCH')
 for k,s in log.items():assert summary['ties'][k]==s['ties']and summary['checks'][k]['diff']==s['diff']
 doc=dict(verified=True,sha=H('summary.json'),inputs=H('raw/closed.json'),worker=H('src/worker.py'),code=H(Path(__file__)),rows=1152,primary_n=128,source_n=32,
          layout_unroll=19554,reconstructed=580,arrays=log,individual=a,paired=b,items=c,tables=d)
 path=D/'checks/independent.json'
 if path.exists():assert path.read_bytes()==canon(doc)+b'\n'
 else:
  with path.open('xb')as h:h.write(canon(doc)+b'\n')
 print({k:v for k,v in doc.items()if k not in ('arrays','sha','inputs','code','worker')})
if __name__=='__main__':main()
