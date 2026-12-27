"""Python first-position readout. No predictions use a source label or another draft."""
from base import *
import numpy as np
def read_logits(row,codes):
 v=row.astype(np.float64)
 assert v.shape==(128256,)and np.isfinite(v).all()
 maximum=np.max(v);u=np.exp(v-maximum)
 x,y=(u[codes[k]].sum() for k in ('Y','N'))
 top=int(v.argmax());tied=int((v==maximum).sum())>1
 label=next((k for k,a in codes.items()if top in a),None)
 z=float((x+y)/u.sum())
 return dict(top=top,first=label,top_tie=tied,Z=z,L=math.log(float(x))-math.log(float(y)),valid=bool(label and not tied and z>=.5))
def pair(row,codes):
 assert row.shape==(2,128256) and row.dtype==np.float32
 a,b=[read_logits(r,codes)for r in row]
 sig=(a['L']-b['L'])/2;level=(a['L']+b['L'])/2;valid=a['valid']and b['valid']
 return dict(pass_q=a,fail_q=b,valid=valid,s=sig,bias=level,call=('P'if sig>0 else 'F'if sig<0 else 'U')if valid else 'U')
def gatetests():
 c={'Y':[1,2],'N':[5,6]}
 def ex(a,b):
  x=np.full((2,128256),-100,dtype='f')
  x[:,5]=0;x[:,1]=a,b
  return x
 for a,b,r in [(2,1,'P'),(-4,-3,'F'),(3,3,'U'),(2,-2,'P'),(-4,2,'F'),(1,5,'F')]:
  z=pair(ex(a,b),c)
  assert z['valid'] and z['call']==r and abs(z['s']-(a-b)/2)<1e-12
 x=ex(1,3);x[0,4]=3
 assert not pair(x,c)['valid']
 x=ex(1,3);x[:,7:]=.5
 assert not pair(x,c)['valid']
 x=ex(1,3);x[0,2]=1
 assert not pair(x,c)['valid']
 return 9
def basic(z):
 agg=collections.Counter()
 for t in z.values():
  agg['n']+=1;agg['valid']+=int(t['valid']);agg['P']+=int(t['call']=='P');agg['F']+=int(t['call']=='F');agg['U']+=int(t['call']=='U')
  a,b=t['pass_q'],t['fail_q']
  agg['both_top_yes']+=int(a['first']==b['first']=='Y');agg['both_top_no']+=int(a['first']==b['first']=='N')
  agg['opposite_top']+=int(t['valid']and a['first']!=b['first'])
 return dict(agg)
def sign(a):return (a>0)-(a<0)
def upper(a,b):
 return sum(math.comb(a+b,j)for j in range(a,a+b+1))/2**(a+b)
def test_a(r):
 key=old(C,'private/control-key.json');mapping=read('private/A.json')
 assert len(mapping)==len(r)==len(key)==32 and set(r)==set(mapping)
 groups={}
 for uid,v in mapping.items():
  e=key[v];groups.setdefault((e['group'],e['k']),{})[e['expected']]=uid
 assert len(groups)==16 and all(set(row)=={'Y','N'}for row in groups.values())
 rows=[]
 for (g,j),u in sorted(groups.items()):
  x,y=r[u['N']],r[u['Y']]
  valid=x['valid']and y['valid']
  rows.append(dict(group=g,i=j,good=u['N'],bad=u['Y'],both=x['call']=='P'and y['call']=='F',both_wrong=x['call']=='F'and y['call']=='P',good_ok=x['call']=='P',bad_ok=y['call']=='F',
        ranked=valid and x['s']>y['s'],reverse=valid and x['s']<y['s'],gap=x['s']-y['s'],pass_only=valid and x['pass_q']['L']>y['pass_q']['L'],fail_only=valid and x['fail_q']['L']<y['fail_q']['L']))
 def counts(a):return {k:sum(t[k]for t in a)for k in ('both','both_wrong','good_ok','bad_ok','ranked','reverse','pass_only','fail_only')}
 by={k:counts([t for t in rows if t['group']==k])for k in sorted({t['group']for t in rows})}
 t=counts(rows);assert len(by)==4;ins=basic(r)
 gates=dict(rows=ins['valid']>=30,both=t['both']>=8,ranked=t['ranked']>=12,each=all(d['both']>=1 for d in by.values()))
 return dict(by=by,totals=t,details=rows,format=ins,requirements=gates,passed=all(gates.values()),allow_B=gates['rows'])
def test_b(r):
 inv={k:v for v,k in read('private/B.json').items()}
 assert set(inv.values())==set(r)and len(r)==256
 def single(n):
  w={key:r[inv[n+'|'+key]]for key in ['A','B','both','none']}
  yes=['A','both'];no=['none','B']
  valid=all(d['valid']for d in w.values())
  def diff(x,y):return w[x]['s']-w[y]['s']
  def flip(x,y):return int({w[x]['call'],w[y]['call']}=={'F','P'})
  h=[('A','none'),('both','B')];l=[('A','both'),('none','B')]
  up=sum(w[x]['valid']and w[y]['valid']and diff(x,y)>0 for x,y in h)
  right=sum(w[x]['call']=='P'and w[y]['call']=='F'for x,y in h)
  average=sum(diff(x,y)for x,y in h)/2;unrelated=sum(abs(diff(x,y))for x,y in l)/2
  return dict(id=n,good=sum(w[t]['call']=='P'for t in yes),bad=sum(w[t]['call']=='F'for t in no),relevant_up=up,relevant_flip=right,
     wrong_flip=sum(flip(x,y)for x,y in h)-right,nuisance=sum(flip(x,y)for x,y in l),
     all_correct=int(right==2),valid=int(valid),both_up=int(up==2),same=int(len({z['call']for z in w.values()})==1 and valid),
     pass_only=sum(w[p]['pass_q']['L']>w[q]['pass_q']['L'] for p,q in h),fail_only=sum(w[p]['fail_q']['L']<w[q]['fail_q']['L'] for p,q in h),
     stronger=int(valid and average>unrelated),effect=average,unrelated=unrelated,pattern=''.join(w[x]['call']for x in ['A','both','none','B']))
 vals=[single(n)for n in sorted(set(j.split('|')[0]for j in inv))]
 def count(groups):
  sub=[t for t in vals if t['id'].split('-')[0]in groups];n=len(sub)
  z={k:sum(t[k]for t in sub)for k in vals[0] if k not in ['id','pattern']}
  z['n']=n
  for k in ('effect','unrelated'):z[k]/=n
  return z
 fam=['add','remain','update','qualify']
 by={k:count([k])for k in fam};assert all(z['n']==16 for z in by.values())
 groups=dict(arithmetic=count(fam[:2]),rule=count(fam[2:]))
 a=basic(r);gates=dict(rows=a['valid']>=244,arithmetic=groups['arithmetic']['all_correct']>=22,rule=groups['rule']['all_correct']>=22)
 return dict(format=a,totals=count(fam),domains=groups,by=by,details=vals,requirements=gates,passed=all(gates.values()))

