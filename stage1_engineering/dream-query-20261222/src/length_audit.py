"""Exact accounting on fixed, already scored texts; no rescoring or threshold search."""
from pathlib import Path
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
assert local('checks/audit-stats.json')['verified']
vectors=local('checks/answers.json'); mapping=local('private/map.json')
jobs={v['uid']:v for v in local('raw/read.json')['rows']}
def log(d):
 uid=d['uid'];p=R/('raw/'+uid+'.npz')
 assert hfile(p)==jobs[uid]['sha256']
 with np.load(p,allow_pickle=False)as z:return z['log'][d['index'],:,2].astype(np.float64)
def delta(ix):
 el=mapping[ix];x=log(el['full'])-log(el['blind'])
 assert abs(math.fsum(x)/len(x)-vectors[ix]['value'])<1.e-12
 return x
def avg(a):return None if not len(a) else math.fsum(a)/len(a)
def part(d):
 assert d['case']=='cross' and not d['trim']
 good=d['incl'].index('Y') if d['incl'].count('Y')==1 else None
 a,b=d['scanned_activities'];u,v=vectors[a],vectors[b]
 assert u['topic']==v['topic']==d['i'] and d['pick']['net']==int(v['value']>=u['value'])
 x,y=delta(a),delta(b)
 S=int(len(x)>len(y));m,n=sorted((len(x),len(y)),reverse=True)
 c,e=(x,y)if not S else (y,x);z=(u,v) if not S else (v,u)
 s=z[0]['value']-z[1]['value'];h=avg(c)-avg(e[:n])
 end=avg(e[n:]);tail_eff=avg(e[:n])-avg(e)
 assert abs(s-h-tail_eff)<1.e-12
 assert m==n or abs(tail_eff-(avg(e[:n])-end)*(m-n)/m)<1.e-12
 assert m>n or tail_eff==0
 def sided(k):
  if m==n:return 'same'
  return 'S' if k==S else 'L'
 dl=sign(d['L'][0]-d['L'][1])
 def sided_chars(k):
  if not dl:return 'same'
  return 'S'if int(dl>0)==k else 'L'
 def trans(g):return g(d['pick']['raw'])+'_'+g(d['pick']['net'])
 f={k:u[k]-v[k] for k in ['first32','rest','shared','other','value','full','blind']}
 return dict(id=d['i'],Y=good,Ychar=sided_chars(good)if good!=None else None,Ytok=sided(good) if good!=None else None,kind=d['kind'],clear='Y'in d['incl'] and 'N'in d['incl'],
  token_change=trans(sided),char_change=trans(sided_chars),offset=tail_eff,head=h,net=s,n=n,m=m,headOfLong=avg(e[:n]),tailOfLong=end,
  boost_short=bool(tail_eff>0),boost_long=bool(tail_eff<0),full_direction=sign(s),head_direction=sign(h),changed_to_short=bool(h<0<s),changed_to_long=bool(h>0>s),
  raw_desirable=d['pass2']['raw'],net_desirable=d['pass2']['net'],net_short_tok=sided(d['pick']['net']),net_short_char=sided_chars(d['pick']['net']),
  flip=d['pick']['net']!=d['pick']['raw'],diff=f)
rs=[part(r) for r in local('checks/by-question.json')if r['case']=='cross'and r['changed_possible']]
def compute(sub):
 neq=[r for r in sub if r['n']!=r['m']]
 z=dict(n=len(sub),token_unequal=len(neq),
     boost_short=sum(q['boost_short']for q in neq),boost_long=sum(q['boost_long']for q in neq),mean_tail_effect=avg([q['offset'] for q in neq]),median_tail_effect=statistics.median(q['offset']for q in neq),
     mean_of_long_head=avg([q['headOfLong'] for q in neq]),mean_of_long_rest=avg([q['tailOfLong']for q in neq]),
     mean_of_matched_length_gap=avg([q['head']for q in neq]),mean_of_observed_gap=avg([q['net']for q in neq]),
     to_short=sum(q['changed_to_short']for q in neq),to_long=sum(q['changed_to_long']for q in neq),
     equal_head=sum(not q['head_direction']for q in neq),equal_net=sum(not q['full_direction']for q in neq),
     raw_to_net_chars=Counter(r['char_change']for r in sub),raw_to_net_tokens=Counter(r['token_change']for r in sub),
     keep_short_chars=Counter(r['net_short_char']for r in sub), keep_short_tokens=Counter(r['net_short_tok']for r in sub),
     by_approval=Counter(str(r['raw_desirable'])+str(r['net_desirable'])for r in sub),
     shift_activation=Counter((r['Ychar']or '-')+'_'+r['char_change']for r in sub))
 return z
u=[x for x in rs if x['Y']!=None];q=[x for x in u if x['clear']]
assert [len(x)for x in [rs,u,q]]==[123,102,82]
sets={'active':rs,'oneY':u,'clear':q}
for c in ('S','L'):sets['clear_Y'+c]=[r for r in q if r['Ychar']==c]
z={k:compute(a)for k,a in sets.items()}
ordered={x['root']:x for x in local('checks/cross-clear.json')}
for r in q:
 y=ordered[r['id']];sg=1-2*r['Y']
 assert y['ourWin']==r['net_desirable']
 assert all(d*sg==y['difference'][k]for k,d in r['diff'].items())
for name in ['first32','rest','shared','other']:
 z['clear'][name]=dict(positive=sum(1 for x in ordered.values()if x['difference'][name]>0),negative=sum(x['difference'][name]<0 for x in ordered.values()),median=statistics.median(x['difference'][name]for x in ordered.values()))
z['detail_sha256']=write('checks/length-ledger.json',rs)
write('checks/length.json',z)
print(canon(z['clear']))
