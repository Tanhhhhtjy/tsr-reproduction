"""Sharp finite comparisons. Units are integers out of 2450. No inputs carrying questions, rationales or answers."""
from pathlib import Path
import sys,json,hashlib,math,itertools,os
from collections import Counter
from functools import lru_cache
import numpy as np
from scipy.optimize import linear_sum_assignment
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
F=E/'dream-fresh-20261216';S=E/'dream-slots-20261221';M=E/'dream-peer-20261218';D=E/'dream-dispatch-20261223'
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
def dig(x):return hashlib.sha256(x.encode()if isinstance(x,str)else x).hexdigest()
def h(p):return dig(p.read_bytes())
def stable(f,x):
 p=R/f;b=(json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
 if p.exists():assert p.read_bytes()==b
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as dest:dest.write(b)
 return dig(b)
pins={};man={}
def link(p,s):
 assert p.resolve().is_relative_to(P)and h(p)==s
 pins[str(p.relative_to(P))]=s
link(P/'analysis'/R.name/'DECISION.md','131861ceced53af8fc31c6970cc212daf6050adb3708bec833ce1bb08ec6dc54')
for z,s in [(F,'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'),(S,'1205cc7cd9efb953ca881ae91bd5f34723639821101187a9bc67c358260a33f2'),(D,'64dcafc7fa9b7336673178578b69bf16d13b9a1dd2a9a4576f4503857e351c2a'),(M,'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9')]:
 f=z/'SHA256SUMS';link(f,s)
 man[z]={str(Path(row[66:])):row[:64]for row in f.read_text().splitlines()}
def read(z,x):
 p=z/x;link(p,man[z][x]);return json.loads(p.read_bytes())
def comb(n,k):return math.comb(n,k)if 0<=k<=n else 0
def subsets(m):
 n=m
 while True:
  yield n
  if n==0:break
  n=(n-1)&m
def optset(x):return [i for i in range(7)if (x>>i)&1]
Tsets=[sorted(m for m in range(128)if m.bit_count()==r) for r in (3,4)]
def masks(items,arm,only):
 v=items[arm]['slots']
 assert len(v)==7 and [s['slot']for s in v]==list(range(7))
 include=lambda s:s['score']==5 or not only
 lo=sum(1<<s['slot']for s in v if include(s)and s['grade']=='Y')
 unk=sum(1<<s['slot']for s in v if include(s)and s['grade']=='?')
 assert not lo&unk
 return lo,unk
@lru_cache(None)
def support(t,h,both):
 assert 0<=both<=min(t,h)
 # independent and complementary misses; arbitrary coupling of misses with the same uniform marginals
 dis=uni=low=high=0
 for k in (3,4):
  m=comb(7-t,k);n=comb(7-h,7-k)
  uni+=m*n
  dis+=0 if both else 35*comb(7-t-h,k-h)
  low+=35*max(0,m+n-35);high+=35*min(m,n)
 assert 0<=low<=dis<=high<=2450 and low<=uni<=high
 return (2450-uni,2450-dis,uni-dis,uni-high,uni-low,high-low)
def pool(r,only):
 tt,u=masks(r,'b',only);hh,v=masks(r,'h',only)
 sig={(t.bit_count(),b.bit_count(),(t&b).bit_count())for t in (tt|x for x in subsets(u))for b in (hh|y for y in subsets(v))}
 cols=list(zip(*(support(*k) for k in sig)))
 return dict(I=[min(cols[0]),max(cols[0])],D=[min(cols[1]),max(cols[1])],diff=[min(cols[2]),max(cols[2])],
             any_I=[min(cols[3]),max(cols[4])],span=max(cols[5]),states=1<<(u|v<<7).bit_count())
def weighted(v,yes,unk):
 known=sum(int(v[i])for i in yes)
 return [known+sum(min(0,int(v[i]))for i in unk),known+sum(max(0,int(v[i]))for i in unk)]
def mat(r):
 # Matrices are indexed by the temporary model's seven-bit mask and the complement of its partner's mask.
 # For disjoint allocation the diagonal agrees with the archived assignment. Lower slot number wins ties.
 pack=r['b']['slots']+r['h']['slots']
 grade=np.array([a['score']if a['score']!=None else -1 for a in pack]+[-1],dtype='f')
 def best(mask,base):
  return max([base+u for u in optset(mask)if grade[base+u]>=0],key=lambda u:(grade[u],-u),default=14)
 out=[];events=0
 for masks0 in Tsets:
  t=np.array([best(q,0)for q in masks0])[:,None]
  b=np.array([best(q^127,7)for q in masks0])[None,:]
  k=np.where(grade[t]>=grade[b],t,b)
  assert all((grade[t.ravel()]==5)==np.array([all(grade[i]==5 and i<7 for i in k[j])for j in range(35)]))
  events+=int(np.count_nonzero(grade[t]!=5))
  out.append(k)
 arr=np.stack(out)
 return arr,np.where(grade[arr]==5,arr,14),events
def selection(row,picks,only):
 flat=row['b']['slots']+row['h']['slots']
 yes=[k for k,x in enumerate(flat)if x['grade']=='Y']
 unk=[k for k,x in enumerate(flat)if x['grade']=='?']
 a=np.bincount(picks.ravel(),minlength=15)
 b=35*np.bincount(np.diagonal(picks,axis1=1,axis2=2).ravel(),minlength=15)
 assert a.sum()==b.sum()==2450
 assert all((a[i]==b[i])for i in range(7)if flat[i]['score']==5)
 # Constant rows of a response-ID matrix make exactly zero contribution to any change.
 # Removing their label variables is safe. Keep the full assignment problem, including zero-weight rows.
 free=picks.copy()
 free[np.all(picks==picks[:,:,:1],axis=2)]=14
 unknown=sorted(set(unk)&set(map(int,np.unique(free))))
 scale=np.zeros(15,dtype=np.int32);scale[yes]=1
 low=high=span=0
 for lab in itertools.product((0,1),repeat=len(unknown)):
  scale[unknown]=lab
  mn=mx=tot=0
  for v in scale[free]:
   tot+=int(v.sum())
   if np.any(v):
    mn+=int(v[linear_sum_assignment(v)].sum())*35
    mx+=int(v[linear_sum_assignment(v,maximize=True)].sum())*35
  low=min(low,mn-tot);high=max(high,mx-tot);span=max(span,mx-mn)
 out=dict(I=weighted(a,yes,unk),D=weighted(b,yes,unk),diff=weighted(b-a,yes,unk),
     any_I=[low,high],span=span,variable_slots=len(unknown),states=2**len(unknown),any_change=bool(np.any(a!=b)),
     variation=int(abs(a-b).sum()//2),empty_I=int(a[14]),empty_D=int(b[14]))
 assert low<=out['diff'][0]<=out['diff'][1]<=high
 if only:assert not any((a[i]or b[i])and flat[i]['score']!=5 for i in range(14))
 return out
def summarize(rows):
 result={}
 for t in ['supply','supply5','choice','choice5']:
  box=[x[t]for x in rows]
  def ss(q):return sum(i[q]for i in box)
  result[t]=dict(**{k:[sum(v[k][i] for v in box)for i in [0,1]]for k in ['I','D','diff','any_I']},span=ss('span'),assignments=ss('states'),
    possible_diff=sum(x['diff']!=[0,0]for x in box),possible_change=sum(x['span']!=0 for x in box),never_less=sum(x['diff'][0]>0 for x in box),never_more=sum(x['diff'][1]<0 for x in box))
  if t.startswith('choice'):result[t].update(variation=ss('variation'),different_distributions=ss('any_change'),emptyI=ss('empty_I'),emptyD=ss('empty_D'),max_unknown=max((z['variable_slots']for z in box),default=0))
 result['topics']=len(rows);result['t_without_5']=sum(a['events'] for a in rows)*35
 result['affected_by_no5']=sum(bool(x['events'])for x in rows)
 return result
def run():
 data=read(S,'checks/paired-slots.json');info=read(S,'checks/binding.json')
 assert info['matched_seed_input_bytes']and info['all_stopped']and info['draws']==3213 and info['roots']==len(data)==459
 assert h(S/'checks/paired-slots.json')==info['rows']
 prev={x['root']:x for x in read(M,'checks/mix-rows.json')}
 chosen=read(D,'checks/choices.json');ds=read(D,'checks/grid.json')
 assert {a['root']for a in data}==set(prev)==set(chosen['rows'])
 keys=[(m,chosen['allocations'].index('s%03d'%m))for m in Tsets[0]+Tsets[1]]
 assert len(keys)==70
 raw={(q['root'],q['arm'],q['slot']):q for q in read(F,'run/slots.json')if q['root']in prev}
 assert len(raw)==6426
 table=[];goods=Counter();seen=set()
 for row in data:
  key=row['root'];ol=prev[key];ref=chosen['rows'][key]
  for j,z in enumerate(row['b']['slots']+row['h']['slots']):
   orig=raw[key,('b'if j<7 else 'h'),j%7]
   assert orig['key']==z['key'] and orig['chars']==z['chars'] and orig['excluded']==z['excluded']
   expect=None if orig['excluded']else z['key']
   assert ref['deck'][j]['id']==expect and ref['deck'][j]['s']==z['score']
   if orig['excluded']:assert z['score'] is None and z['grade'] is None and ref['deck'][j]['digest']is None
   if not z['excluded']:
    assert z['key'] not in seen;seen.add(z['key']);goods[z['grade']]+=1
  full,five,events=mat(row)
  expected=np.diagonal(full,axis1=1,axis2=2).ravel().tolist()
  previous=[ref['index'][i]if ref['index'][i]>=0 else 14 for m,i in keys]
  assert expected==previous
  a=pool(row,False);b=pool(row,True)
  assert a['I']==ol['C'] and b['I']==ol['C5']
  x=selection(row,full,False);y=x if np.array_equal(full,five)else selection(row,five,True)
  assert y['I']==ol['select']
  assert x['span']<=35*events and y['span']<=35*events
  table.append(dict(root=dig(key),stratum=ol['group'],events=events,supply=a,supply5=b,choice=x,choice5=y))
 assert len(seen)==5592 and goods==Counter({'Y':601,'N':2213,'?':2650,'U':128})
 groups={'all':summarize(table)}
 for sub in sorted({z['stratum']for z in table}):groups[sub]=summarize([z for z in table if z['stratum']==sub])
 for metric,field in [('supply','potential'),('choice','selected')]:
  for i,value in enumerate(groups['all'][metric]['D']):assert value==35*sum(ds['s%03d'%m][field][i]for m,_ in keys)
 out=dict(rows=stable('checks/rows.json',table),sources=pins,units=2450,old_placement_comparisons=len(keys)*len(data),counts=goods,groups=groups,script=h(Path(__file__)),training_steps=0,review=0,model_calls=0)
 print(stable('summary.json',out))
 for g,r in groups.items():
  print(g,r['topics'],r['affected_by_no5'],round(r['t_without_5']/2450,4))
  for metric in ['supply','choice','supply5','choice5']:
   u=r[metric];print(metric,*[[round(e/2450,5)for e in u[k]]for k in ['I','D','diff','any_I']],round(u['span']/2450,5),u['possible_diff'],u['possible_change'])
if __name__=='__main__':run()
