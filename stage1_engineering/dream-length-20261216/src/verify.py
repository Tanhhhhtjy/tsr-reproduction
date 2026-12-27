"""Independently check receipts from numeric arrays and sealed counts on CPU."""
from pathlib import Path
import numpy as np, math,collections,json,hashlib,statistics as st,csv,subprocess
R=Path(__file__).resolve().parents[1]
F,D,L,O=[R.parent/('dream-'+n+'-20261216')for n in ('fresh','pair-shift','history-read','opportunity')]
def get(x):return json.loads(x.read_bytes())
def c(n):return get(R/'checks'/(n+'.json'))
def eq(a,b,tol=1e-10):assert abs(a-b)<tol,(a,b)
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def archive():
 r={}
 for path,p in [(F,'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'),(D,'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'),(L,'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'),(O,'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')]:
  f=path/'SHA256SUMS'
  assert sha(f)==p
  subprocess.run(['sha256sum','--quiet','-c',f.name],cwd=path,check=True)
  r[path.name]=dict(sha256=p,n=len(f.read_bytes().splitlines()))
 return r
def verify_ends():
 parent_rows=c('endpoint-rows'); assert len(parent_rows)==139; peer=c('others');votes=get(O/'rows.json');orig=get(L/'rows.json')
 mp=get(D/'inputs/mapping.json'); ids={f:get(f/'inputs/layouts.json')for f in [D,L]}
 by=collections.defaultdict(list)
 for r in peer:by[r['j']].append(r)
 mx=0.;n=0;out=collections.defaultdict(list)
 for v in parent_rows:
  i=v['archive_id'];hr=votes[i]['directions']['HR']
  assert v['hm']==votes[i]['votes']['H'] and v['rm']==votes[i]['votes']['R']
  assert v['pair']==('H' if all(x and x>0 for x in hr)else 'R' if all(x and x<0 for x in hr)else 'other')
  for f in [D,L]:
   cs=ids[f][i]['candidates']
   if f==D:
    targets=[(v[k],mp[i][k],k)for k in 'HR']
   else:
    targets=[(v['H_large'],mp[i]['H'],'H_large')]
    if 'peer'in v:
     eligible=[r for r in orig[i]['slots']if r['a']=='H'and not r['seen_negative']and not r['seen_positive']]
     target=min(eligible,key=lambda r:(abs(r['n']-mp[i]['Hn']),r['slot']))
     targets.append((v['peer'],target['answer'],'peer'))
    arc={(x['a'],x['answer']):x for x in orig[i]['slots']if not x['seen_negative']and not x['seen_positive']}
    assert len(arc)==len(by[v['j']])
    for pos in by[v['j']]:
     h=cs[pos['candidate']]['answer'];u=arc[pos['arm'],h]
     assert u['mark']==pos['mark']and u['L']==pos['chars']and u['L']<=2500
     targets.append((pos,h,'other_'+pos['arm']))
   for model,field in [('M1','before'),('Mf1','after')]:
    with np.load(f/'raw'/model/(i+'.npz'),allow_pickle=False)as z:
     rows=np.split(z['log'],np.cumsum([len(a['suffix']) for a in cs])[:-1])
    for r,h,k in targets:
     ix=next(t for t,p in enumerate(cs)if p['answer']==h)
     j=cs[ix]['suffix'].index(128001)
     assert j+3==len(rows[ix])
     x,y=map(float,rows[ix][j,:2])
     value=math.exp(x-y)
     mx=max(mx,abs(value-r[field]))
     eq(value,r[field],5e-5)
     n+=1;out[k,field].append(value)
 assert len(out["H","before"])==len(parent_rows)==139 and len(peer)==1493 and n==4088
 for k in ['H','R','H_large','peer']:
  u=c('endpoints')['all'][k]
  for field in ['before','after']:eq(st.mean(out[k,field]),u[field],.00001)
  a,b=out[k,'before'],out[k,'after']
  assert u['lower']==sum(x>y for x,y in zip(a,b))
 for arm in ['B','H']:
  for mark in ['YY','NN',None]:
   sums=collections.defaultdict(list)
   for t in peer:
    if t['arm']==arm and (not mark or t['mark']==mark):sums[t['j']].append(t['after']-t['before'])
   key=arm+('_'+mark if mark else '')
   s=c('robust')['panels'][key]['prompt_average']
   eq(st.mean(st.mean(a)for a in sums.values()),s['delta'])
   assert len(sums)==s['n'] and sum(sum(x)<0 for x in sums.values())==s['down']
  d=[]
  for key,points in by.items():
   y=[[p['chars'] for p in points if p['arm']==arm and p['mark']==label]for label in ['YY','NN']]
   if all(y):d.append(st.mean(y[0])-st.mean(y[1]))
  w=c('quality')['same_question_unselected'][arm]
  assert len(d)==w['n']and sum(x>0 for x in d)==w['longer']
  eq(st.mean(d),w['mean'])
 return dict(n_probability_reads_including_crosschecks=n,first_end_abs_difference_max=mx,pairs=len(parent_rows),other_slots=len(peer))
def verify_new():
 s=c('new')['all']; subjects=get(F/'run/questions-measured.json')
 ids={r['root']:j for j,r in enumerate(subjects)}
 ex=np.zeros((459,2,7,4),int)
 keep=0
 for t in get(F/'run/slots.json'):
  if t['root']in ids:
   index=(ids[t['root']],int(t['arm']=='b'),t['slot'])
   ex[index]=[t['chars'],t['tokens'],t['chars']>2500,int(not t['excluded'])]; keep+=1
 assert keep==6426
 delta=np.diff(ex.mean(axis=2),axis=1).reshape(459,4)
 delta[:,-1]*=7
 rng=np.random.default_rng(20261216)
 boot=np.zeros((20000,4))
 for group in ('concept','plan','creative'):
  y=delta[[j for j,r in enumerate(subjects)if r['kind']==group]]
  for k in range(0,20000,1000):
   sample=rng.choice(len(y),(1000,len(y)))
   counts=np.zeros_like(sample)
   np.add.at(counts,(np.arange(1000)[:,None],sample),1)
   boot[k:k+1000]+=counts@y
 for col,name in enumerate(('chars','tokens','over','usable')):
  a=s['paired'][name]
  eq(np.mean(delta[:,col]),a['delta'])
  assert int(np.count_nonzero(delta[:,col]>0))==a['larger']
  assert np.allclose(np.percentile(boot[:,col]/459,[2.5,97.5]),a['interval'],rtol=0,atol=1e-10)
 m=ex[:,0,:,3].astype(bool)&ex[:,1,:,3].astype(bool)
 eq(float((ex[:,1,:,0]-ex[:,0,:,0])[m].mean()),s['both_legal_gap'])
 assert m.sum()==s['both_legal_slots']
 cells=list(csv.DictReader((F/'counts/paired-cells.csv').open()))
 for arm,key in [('M1','h'),('Mf1','b')]:
  assert sum(int(t['questions'])for t in cells if t[arm]in['MISSED','SELECTED'])==s[key]['covered']
  assert sum(int(t['questions'])for t in cells if t[arm]=='SELECTED')==s[key]['first']
  assert sum(v['same_prefix'][key]for v in get(F/'checks/availability-descriptive.json')['availability'].values())==s[key]['matched']
  hits=[r for r in subjects if r[key]['label']in['MISSED','SELECTED']]
  assert sum(r[key]['read']>min(r['h']['available'],r['b']['available']) for r in hits)==s[key]['unmatched_first_hit']
 return dict(questions=len(ids),slots=keep,intervals='independent multinomial count calculation with original index stream',resamples=len(boot))
if __name__=='__main__':
 doc=dict(sources=archive(),training=c('verify-pairs'),new=verify_new(),observed_end=verify_ends(),passed=True)
 print(doc['observed_end'],doc['new'])
 (R/'checks'/'verification.json').write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
