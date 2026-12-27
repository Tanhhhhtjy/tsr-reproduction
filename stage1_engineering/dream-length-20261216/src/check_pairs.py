"""Second implementation. Parse the original ratings, avoiding imports from replay or upstream.
Extra diagnostic: count feasible near-length ties only, no substitute examples exported.
"""
from pathlib import Path
import json,collections,math,hashlib,re,statistics as st
root=Path(__file__).resolve().parents[1]
B=root.parent/'judge-stage1-20261119/rebuild/run/data/iter1'
def read(p):return json.loads(p.read_bytes())
def write(file,v):(root/'checks'/file).write_text(json.dumps(v,indent=1,sort_keys=True,allow_nan=False)+'\n')
def parse(record):
 assert len(record['responses'])==len(record['judgments'])==7
 ret=[]
 for y,js in zip(record['responses'],record['judgments']):
  if not (len(js)==1 and type(js[0])is str):continue
  nums=re.findall(r'(?i)\bscore:\s*(\S+)',js[0])
  if len(nums)!=1:continue
  raw=nums[0].strip('*'+'`').rstrip('.,;')
  if not re.fullmatch(r'[+-]?(\d+[.]?\d*|[.]\d+)',raw):continue
  val=float(raw)
  if 0<=val<=5:ret.append((y,val))
 return ret
def near(z):
 return dict(n=len(z),now=sum(abs(t['delta'])<=100 for t in z),any=sum(t['both_min']<=100 for t in z),fixed_pos=sum(t['hold_H_min']<=100 for t in z),
    always_longer=sum(t['min_signed']>0 for t in z),always_shorter=sum(t['max_signed']<0 for t in z),always_gt100=sum(t['min_signed']>100 for t in z),always_lt_minus100=sum(t['max_signed']< -100 for t in z),
    singleton_R=sum(t['R_distinct']==1 for t in z),singleton_H=sum(t['H_distinct']==1 for t in z),R_unique_if_fixed_H=sum(t['fixed_R_distinct']==1 for t in z),
    R_below_pool_mean=sum(t['R_difference']<0 for t in z),R_mean_minus_own_pool_mean=st.fmean(t['R_difference'] for t in z),H_mean_minus_own_pool_mean=st.fmean(t['H_difference'] for t in z),mae_now=st.fmean(abs(t['delta'])for t in z),min_mae_fixed_positive=st.fmean(t['hold_H_min']for t in z),min_mae=st.fmean(t['both_min']for t in z))
def go():
 train=[json.loads(s)for s in (B/'D1/train.json').read_bytes().splitlines()]
 C=read(B/'1_chosen_judgement.json');P=read(B/'1_rejected_judgement.json')
 pairs=read(root/'checks/pairs.json');meta=read(root/'checks/training.json')
 z=[];tot=0;failed=collections.Counter();stage=collections.defaultdict(list)
 for i in range(5000):
  c=parse(C[i]);p=parse(P[i])
  h=max(s for y,s in c);l=min(s for y,s in c+p)
  if l>=h:failed['nonpositive_score_gap']+=1;continue
  usepast=min(s for _,s in c)>l
  rsrc=p if usepast else c
  hpool=[x for x,v in c if v==h]
  rpool=[x for x,v in rsrc if v==l]
  ways=[(x,y)for x in hpool for y in rpool if x.strip()!=y.strip()]
  if not ways:failed['no_distinct_text_pair']+=1;continue
  ways=[(x,y) for x,y in ways if len(x)<=2500]
  if not ways:failed['no_chosen_within_character_limit']+=1;continue
  ix=len(z);u=train[ix];v=pairs[ix]
  H,R=ways[0];tot+=len(ways)
  assert u['chosen'][-1]['content']==H and u['rejected'][-1]['content']==R
  assert C[i]['prompt']==P[i]['prompt']==u['prompt']
  assert (v['j'],v['i'],v['s'],v['hi'],v['lo'],v['d'])==(ix,i,'M0'if usepast else'Mi',h,l,len(H)-len(R))
  for name,hi,lo,cap in [('uncapped',0,0,0),('capped',0,0,1),('high',1,0,1),('low',0,1,1),('both',1,1,1)]:
   u1=[x for x,vv in c if (not hi or vv==h)and(not cap or len(x)<=2500)]
   u2=[x for x,vv in rsrc if not lo or vv==l]
   d=[len(x)-len(y)for x in u1 for y in u2 if x.strip()!=y.strip()]
   w=v['stages'][name]
   assert len(d)==w['pairs'] and abs(sum(d)/len(d)-w['chars'])<1e-10 and abs(sum(x>0 for x in d)/len(d)-w['long'])<1e-10
   stage[name].append(sum(d)/len(d))
  diff=[len(x)-len(y)for x,y in ways]
  z.append(dict(j=ix,s=v['s'],gap=v['gap'],delta=v['d'],both_min=min(map(abs,diff)),hold_H_min=min(abs(len(y)-len(H)) for x,y in ways if x==H),min_signed=min(diff),max_signed=max(diff),
    R_distinct=len(set(t[1]for t in ways)),H_distinct=len(set(t[0]for t in ways)),fixed_R_distinct=len({y for x,y in ways if x==H}),
    R_difference=len(R)-st.fmean(len(y) for y,_ in rsrc if y.strip()!=H.strip()),H_difference=len(H)-st.fmean(len(x) for x,_ in c if len(x)<=2500 and x.strip()!=R.strip())))
 assert failed==meta['omitted']and tot==41277 and len(z)==len(train)==3965
 assert len({t['prompt']for t in train})==meta['groups']['all']['questions']==3949
 avg={k:sum(v)/len(v) for k,v in stage.items()}
 a,b,h,l,t=map(avg.get,['uncapped','capped','high','low','both'])
 d=[a,b-a,(h-b+t-l)/2,(l-b+t-h)/2,sum(w['delta']for w in z)/len(z)-t]
 assert all(abs(x-meta['groups']['all']['contribution']['chars'][k])<1e-8 for k,x in zip(['pools','cap','high','low','first'],d))
 stats=read(B/'D1/stats.json')
 assert len(z)==stats['n_pairs']and sum(t['delta']>0 for t in z)==2623
 by={k:near([t for t in z if rule(t)]) for k,rule in [('all',lambda t:True),('M0',lambda t:t['s']=='M0'),('Mi',lambda t:t['s']=='Mi'),('gap1',lambda t:t['gap']==1),('large_gap',lambda t:t['gap']>1)]}
 write('capacity-rows.json',z);write('capacity.json',by)
 write('verify-pairs.json',dict(valid=True,reparsed=70000,matched_pairs=len(z),dropped=failed,combinations=tot,stages=avg,symmetric=d,implementation='independent raw scan, no imported pairing code'))
 print('independent',len(z),tot,failed)
 print(by['all'])
 for k in ['M0','Mi','gap1','large_gap']:
  a=by[k];print(k,*(a[m]for m in ['n','now','fixed_pos','any','always_gt100','singleton_R']))
if __name__=='__main__':go()
