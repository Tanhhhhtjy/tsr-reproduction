"""Post hoc same-question length-direction check on frozen measurements only."""
from pathlib import Path
import os,sys,itertools,statistics,math
from fractions import Fraction as Fr
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
import numpy as np
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
core=local('summary.json')
assert core['route']=='NO_SELECTION_SUPPORT'
plan=hfile(A/'LENGTH.md')
assert core['evidence']['checks/stats.json']==hfile(R/'checks/stats.json')
sc=local('checks/stats.json')
assert hfile(R/'checks/scored-rows.json')==sc['pins']['rows']
ds=local('checks/scored-rows.json')
old=[x for x in ds if x['role']=='old']
pre={b['id']:b for b in local('raw/read.json')['rows']}
archive_rows=local('private/ties.json')
orig={(r['root'],r['key']):pre[r['id']] for r in archive_rows}
links=local('checks/bounds-independent.json')['direct_by_id']
def avg(v):return sum(v,Fr())/len(v)
def sig(x,y):return int(x>y)-int(x<y)
def one(z):return Fr(1+z,2)
def desc(a):
 if not a:return None
 b=np.array(a,dtype=float);rng=np.random.default_rng(20261221);n=len(b)
 sim=np.concatenate([b[rng.integers(0,n,(1000,n))].mean(axis=1) for _ in range(100)])
 sim.sort()
 return dict(n=len(b),mean=float(np.mean(b)),above_half=sum(x>Fr(1,2) for x in a),below_half=sum(x<Fr(1,2) for x in a),interval=[float(sim[2499]),float(sim[97499])])
def counts(x):
 if not x:return None
 return dict(n=len(x),minimum=min(x),p10=float(np.quantile(x,.1)),median=statistics.median(x),p90=float(np.quantile(x,.9)),maximum=max(x))
def pairs(x):
 q=x['g'];c=x['chars'];s=x['scores']
 return [(i,j,c[i]-c[j],sig(s[i],s[j])) for i in range(len(q)) if q[i]=='Y' for j in range(len(q)) if q[j]=='N']
def per_item(z):
 return dict(choices=len(z),good=avg([one(y) for i,j,dl,y in z]),long=avg([one(y*sig(dl,0)) for i,j,dl,y in z]),length_alone=avg([one(sig(dl,0)) for i,j,dl,y in z]))
def surrounding(x):
 q=x['g'];c=x['chars'];s=x['scores'];out=[]
 for i,y in enumerate(q):
  if y not in ('Y','N'):continue
  op='N' if y=='Y' else 'Y'
  a=sorted((abs(l-c[i]),j) for j,l in enumerate(c) if l<c[i] and q[j]==op)
  b=sorted((abs(l-c[i]),j) for j,l in enumerate(c) if l>c[i] and q[j]==op)
  if not a or not b:continue
  j=a[0][1];k=b[0][1]
  v=sig(s[i],s[j])*(1 if y=='Y' else -1)
  w=sig(s[i],s[k])*(1 if y=='Y' else -1)
  status='tie' if 0 in [v,w] else 'both' if v==w==1 else 'neither' if v==w==-1 else 'prefers_longer' if s[k]>s[j] else 'prefers_shorter'
  out.append(dict(tag=y,indices=[j,i,k],status=status,correct=(1+v)/2+(1+w)/2))
 return out
def analysis(ds):
 rec=[];triples=[];roll=defaultdict(list);ct=Counter()
 for x in ds:
  if not x['Y']*x['N']:continue
  z=pairs(x)
  assert len(z)==x['Y']*x['N']
  ct.update(['pairs']*len(z))
  sp={};single={}
  for key,group in [('all',z),('near',[t for t in z if abs(t[2])<=100])]:
   if not group:continue
   g=per_item(group)
   for kind in ('long','good','length_alone'):
    roll[key+'_'+kind].append(g[kind])
   sp[key]={k:str(v) for k,v in g.items()}
   a=[t for t in group if t[2]>0];b=[t for t in group if t[2]<0]
   if not (a and b):continue
   hi=per_item(a);lo=per_item(b)
   for metric in ['good','long','length_alone']:
    v=(hi[metric]+lo[metric])/2
    roll[key+'_balanced_'+metric].append(v)
    sp[key]['both_'+metric]=str(v)
   assert (hi['length_alone']+lo['length_alone'])/2==Fr(1,2)
   roll[key+'_within_longY'].append(hi['good']);roll[key+'_within_shortY'].append(lo['good'])
   roll[key+'_within_diff'].append((hi['good']-lo['good']+1)/2)
   ct[key+'_both_orientations']+=1
  t=surrounding(x);triples+=t
  if t:roll['triples_by_root'].append(sum(p['correct'] for p in t)/(2*len(t)))
  rec.append(dict(i=x['i'],role=x['role'],slices=sp,triple=t))
 return dict(roots=len(rec),counts=ct,c_stat={k:desc(v) for k,v in roll.items()},middle=dict(all=Counter(t['status'] for t in triples),good=Counter(t['status'] for t in triples if t['tag']=='Y'),bad=Counter(t['status'] for t in triples if t['tag']=='N'))),rec
def moves(w):
 switch=[];control=[];gap=[]
 for x in w:
  if not x['run']:continue
  i=x['i'];k=x['pick']
  u=sorted(x['scores'],reverse=True)
  gap.append(u[0]-u[1])
  if k==0:continue
  new=x['outcome']['J1'];old=x['prior']
  z=new=='Y';pre=old=='Y';d=x['chars'][k]-x['chars'][0]
  direct=links.get(i,{}).get(x['key'][k])
  switch.append(dict(i=i,length_change=d,from_to=old+new,qualified='gain' if z and not pre else 'loss' if pre and not z else 'both' if pre else 'neither',
   direction='longer' if d>0 else 'shorter' if d<0 else 'equal',R=x['R'],old_direct=x['old_direct'],selected_direct=direct,delta=u[0]-x['scores'][0]))
  if x['old_direct']=='under' and z:control.append(i)
 by={}
 for z in ('longer','shorter','equal','all'):
  sub=[v for v in switch if v['direction']==z or z=='all']
  di=[v['selected_direct']['outcome'] for v in sub if v['selected_direct'] is not None]
  by[z]=dict(n=len(sub),transitions=Counter(x['from_to'] for x in sub),counts=Counter(x['qualified'] for x in sub),
             length_delta=counts([x['length_change'] for x in sub]),new_known=Counter(di),unknown_direct=len(sub)-len(di))
 return dict(switch=by,switched_to_Y_previously_under=control,top_gap=counts(gap),under_by_grade=Counter(x['outcome']['J1'] for x in w if x['old_direct']=='under')),switch
def score_dist(arm):
 out={}
 for k in ['Y','N','U','all']:
  z=[orig[x['i'],u] for x in ds if x['role']==arm for u,g in zip(x['key'],x['g']) if (x['i'],u) in orig and (k=='all' or g==k)]
  if not z:continue
  out[k]=dict(n=len(z),mode=Counter(int(np.argmax(t['digit_logits']))+1 for t in z),expectation=counts([t['expected'] for t in z]),five_probability=counts([t['prob'][-1] for t in z]))
 return out
def main():
 tab={};detailed=[]
 for role in ['old','fresh']:
  t,rec=analysis([x for x in ds if x['role']==role]);detailed+=rec
  tab[role]=dict(**t,dist=score_dist(role))
  for label in ['near','all']:
   assert abs(tab[role]['c_stat'][label+'_good']['mean']-sc['comparisons'][role][label]['topic_mean'])<1e-12
  print(role,canon({g:s for g,s in tab[role]['c_stat'].items() if g in ['near_good','near_length_alone','all_long','all_balanced_good','all_balanced_long','all_within_longY','all_within_shortY','triples_by_root']}))
  print('middle',tab[role]['middle'],'mode',dict(tab[role]['dist']['all']['mode']))
 hist,ml=moves(old);full,_=moves([t for t in old if t['all5']])
 print('switches',[(k,v['n'],v['counts']) for k,v in hist['switch'].items()])
 print('fixed',hist['switch']['all']['new_known'],hist['switched_to_Y_previously_under'])
 rows=write('checks/length-rows.json',dict(pairs=detailed,switches=ml))
 write('checks/length.json',dict(stat=tab,switches=hist,full=full,pins={'plan':plan,'program':hfile(Path(__file__)),'scored':sc['pins']['rows'],'source':hfile(R/'raw/read.json'),'stats':hfile(R/'checks/stats.json'),'links':hfile(R/'checks/bounds-independent.json'),'rows':rows}))
if __name__=='__main__':main()

