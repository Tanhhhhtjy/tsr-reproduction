"""After all positions are sealed, join original focal points. Preserve exact midranks and ties."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
verify()
assert sha(R/'checks/lock.json')=='712115c6d4c607c8f5a90ed378db7ae6aa2dd483d114534d2663425083167ce0'
assert load('checks/lock.json')['profiles']==sha(R/'checks/profiles.json')
profiles=load('checks/profiles.json')
events=arch(L,'checks/local-bound.json')['events']
old=arch(L,'checks/local.json')['events']
voted={z['i']:z for z in arch(Q,'private/rows.json') if z['case']=='same'}
history=arch(H,'inputs/layouts.json')
def loc(n,p):
 assert 0<=p<n
 return max(0,min(p-12,n-24))
def pval(x,y):
 return sum(math.comb(x+y,j) for j in range(x,x+y+1))/2**(x+y)
def relative(p,m,n):
 return ((2*p+1)*n)//(2*m)
assert relative(0,4,8)==1 and relative(3,4,8)==7 and relative(3,7,3)==1
assert pval(5,0)==1/32 and pval(0,0)==1 and loc(23,0)==0 and loc(43,42)==19
rows=[];raw={}
for e,prev in zip(events,old,strict=True):
 i=e['root'];r=voted[i];pair={v['token']:v for v in r['items']}
 assert r['scored'] and e['q']==prev['q']==r['q']and e['seq']==prev['seq']
 d=dict(key=i,seq=e['seq'],prior=e['prior'],truncated=e['prompt_trim'],same_length=abs(e['N']['chars']-e['Y']['chars'])<=100,signal={})
 p=e['focus']['token']
 assert prev['locate']['point']==p
 rec={};data={}
 for arm in ('N','Y'):
  j=e[arm];h=j['answer'];v=profiles[h];n=v['n'];m=v['m']
  assert j['n']==n and pair[h]['L']==j['chars']and pair[h]['grade']==arm and bool(v['trim'])==d['truncated']
  g,=[z for z in history[i]['candidates'] if z['answer']==h]
  if arm=='N':assert g['suffix'][5+p]==e['focus']['tid']
  q=p if arm=='N' else relative(p,e['N']['n'],n)
  a=loc(n,q);b=loc(n,n-1-q);k=min(24,n)
  assert a<=q<a+k and b<=n-1-q<b+k
  rec[arm]=dict(key=h,n=n,position=q,start=a,mirror_start=b,width=k,overlap=max(0,k-abs(a-b)),overlap_query=sum(a<=j<a+k for j in v['copy']))
  data[arm]={name:(F(vals[a],2*m),F(vals[b],2*m))for name,vals in v['s'].items()}
 d['index']=rec;d['copy']=any(v['overlap_query']>0 for v in rec.values());d['overlap']=any(v['overlap']>0 for v in rec.values())
 for name in ('net','full','blind'):
  x,xr=data['N'][name];y,yr=data['Y'][name]
  f=dict(N=x,Y=y,mirrored_N=xr,mirrored_Y=yr,within=x-F(1,2),paired=x-y,mirror=(x-y)-(xr-yr))
  raw[i,name]=f;d['signal'][name]={k:float(t)for k,t in f.items()}
 rows.append(d)
assert len(rows)==len(set(z['key']for z in rows))==43 and len(raw)==129
def summary(sub,name):
 vs=[raw[e['key'],name] for e in sub]
 if not vs:return dict(n=0)
 res=dict(n=len(vs),mean={},median={},test={})
 for k in vs[0]:
  z=[t[k]for t in vs]
  res['mean'][k]=float(statistics.mean(z));res['median'][k]=float(statistics.median(z))
  if k in reference()['sides']:
   a=sum(v>0 for v in z);b=sum(v<0 for v in z)
   res['test'][k]=dict(w=a,l=b,t=len(z)-a-b,p=pval(a,b))
 res['lowest_quarter']=sum(t['N']>=F(3,4)for t in vs)
 res['lowest_quarter_and_paired']=sum(t['N']>=F(3,4)and t['paired']>0 for t in vs)
 res['all_directions']=sum(all(t[k]>0 for k in reference()['sides'])for t in vs)
 return res
cases={'all':rows}
for k in ('truncated','same_length','copy','overlap'):
 for val in [True,False]:cases[k+'_'+str(val)]=[v for v in rows if v[k]==val]
out={k:{b:summary(a,b)for b in ('net','full','blind')}for k,a in cases.items()}
assert out['truncated_False']['net']['n']==41 and out['same_length_True']['net']['n']==16
passed=all(t['p']<=.05 for t in out['all']['net']['test'].values())
proof=save('checks/paired.json',rows)
res=dict(route='REVIEW_LOCALIZATION_ONLY' if passed else 'STOP_LOCAL_SUPPORT',tests=out,inputs=pins,paired=proof,script=sha(Path(__file__)))
print(save('checks/stats.json',res))
print(res['route'],out['all']['net'])

