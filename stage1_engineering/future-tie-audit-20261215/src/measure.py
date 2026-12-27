"""Prespecified matched transitions on independent single-answer ratings."""
from pathlib import Path
import collections,itertools,statistics,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,P,get,sha,pin,put
def verdict(b):
 assert len(b)==2 and all(t in 'YNUX' for t in b)
 if 'X' in b:return 'X'
 if 'U' in b:return 'U'
 return b[0] if b[0]==b[1] else 'S'
def boot(p,q,n):
 # Exact discrete empirical paired bootstrap distribution of the sum.
 assert 0<=p+q<=n and min(p,q)>=0
 if not n:return None
 freq=[1]
 for _ in range(n):
  a=[0]*(len(freq)+2)
  for j,v in enumerate(freq):
   a[j]+=q*v;a[j+1]+=(n-p-q)*v;a[j+2]+=p*v
  freq=a
 assert sum(freq)==n**n
 def cutoff(k):
  return next(j-n for j,v in enumerate(itertools.accumulate(freq)) if v*40>=k*n**n)
 return [cutoff(k)/n for k in (1,39)]
def paired(n,g,l):
 m=g+l
 p=min(1.,2*sum(math.comb(m,k) for k in range(min(g,l)+1))/(2**m))
 return dict(n=n,gain=g,loss=l,net=g-l,difference=(g-l)/n if n else None,bootstrap95=boot(g,l,n),discordant=m,exact_p=p if n else None)
def stats(lines):
 counts=collections.Counter(t['pair'] for t in lines)
 s=counts['NY'];t=counts['YN'];n=s+t+counts['YY']+counts['NN']
 d1=collections.Counter(t['pair'][0] for t in lines);d2=collections.Counter(t['pair'][1] for t in lines)
 new=sum(v for k,v in counts.items() if k[0]!='Y' and k[1]=='Y')
 lost=sum(v for k,v in counts.items() if k[0]=='Y' and k[1]!='Y')
 bounds=[d2['Y']+d1['N']-len(lines),len(lines)-d2['N']-d1['Y']]
 return dict(n=len(lines),complete=n,both_good=counts['YY'],both_fail=counts['NN'],uncertain=len(lines)-n,transition=counts,D1=d1,D2=d2,clear=paired(n,s,t),confirmed=paired(len(lines),new,lost),net_completion_bounds=bounds)
def length(rows):
 if not rows:return dict(n=0)
 d=[r['delta'] for r in rows]
 return dict(n=len(d),mean_D1=statistics.mean(r['L1'] for r in rows),mean_D2=statistics.mean(r['L2'] for r in rows),mean_delta=statistics.mean(d),median_delta=statistics.median(d),median_absolute=statistics.median(map(abs,d)),longer=sum(k>0 for k in d),shorter=sum(k<0 for k in d),equal=d.count(0),within100=sum(abs(k)<=100 for k in d))
def combine():
 spec=get(R/'protocol.json');f=get(R/'freeze.json')
 assert pin(R/'protocol.json')==f['sha256']=='b12f1c4c9c4bbd77df4d065783a9fed7c0050ab6bad460e0f6c4c64e0bd4e255'
 for k,h in spec['bindings'].items():assert pin(P/k)==h,k
 assert {v.parent.name for v in (R/'review').glob('*/receipt.json')}==set(spec['packets'])
 rec=[z.split() for z in (R/'logs/returns.txt').read_text().splitlines() if z.strip()]
 assert len(rec)==len(dict(rec))==6 and set(dict(rec))==set(spec['packets'])
 src=get(R/'checks/rows.json'); m=get(R/'private/map.json');marks=collections.defaultdict(list);sealed={}
 for series in spec['panels']:
  seen=set()
  for seat in series:
   a=R/'review'/seat;raw=get(a/'packet.json');t=get(a/'receipt.json');q=get(a/'votes.json')
   assert t['utc']>=f['utc'] and t['complete'] and len(raw)==len(q)==t['n']==spec['packets'][seat]['n']
   assert pin(a/'votes.json')==pin(a/'progress.json')==t['votes']==dict(rec)[seat]
   assert pin(a/'packet.json')==t['packet']==spec['packets'][seat]['sha256']
   assert len(set(k['prompt'] for k in raw))==len(raw) and set(q)==set(m[seat])
   for v in raw:
    uid=v['id'];i,side=m[seat][uid];b,r=q[uid]
    assert b in ['Y','N','U','X'] and 3<=len(r)<=220 and set(v)=={'id','answer','prompt'}
    assert i not in spec['precluded'] and (i,side) not in seen
    assert sha(v['prompt'])==src[i]['q'] and sha(v['answer'])==src[i][side]
    marks[i,side].append(b);seen.add((i,side))
   sealed[seat]=t
  assert seen=={(i,s) for i in src if i not in spec['precluded'] for s in ('D1','D2')}
 put(R/'checks/seals.json',sealed)
 rows={};restricted={}
 for i,z in src.items():
  if i in spec['precluded']:continue
  x,y=[''.join(marks[i,k]) for k in ('D1','D2')]
  v=verdict(x)+verdict(y)
  if 'X' in v:restricted[i]={k:z[k] for k in ['q','D1','D2','negative']}
  rows[i]=dict(L1=z['L1'],L2=z['L2'],delta=z['L2']-z['L1'],D1=x,D2=y,pair=v,risk='X' in v)
 put(R/'checks/restricted.json',restricted);put(R/'rows.json',rows)
 valid=[v for v in rows.values() if not v['risk']]
 groups={}
 for tag,fn in [('near',lambda v:abs(v['delta'])<=100),('longer_over100',lambda v:v['delta']>100),('shorter_over100',lambda v:v['delta']<-100)]:
  groups[tag]=stats([v for v in valid if fn(v)])
 panels=[stats([{'pair':r['D1'][b]+r['D2'][b]} for r in valid]) for b in [0,1]]
 lengths={'all':length(valid)}
 for k in ('NY','YN','YY','NN','other'):lengths[k]=length([v for v in valid if v['pair']==k or (k=='other' and any(j in v['pair'] for j in 'SU'))])
 result=dict(protocol=f['sha256'],state='DEVELOPMENT_AUDIT_ONLY',code=pin(Path(__file__)),rows=pin(R/'rows.json'),pre_screen=spec['original_n'],precluded=len(spec['precluded']),delivered=len(rows),votes=len(marks)*2,withdrawn=sorted(restricted),main=stats(valid),lengths=lengths,groups=groups,panels=panels,review_independence='same-family',acceptance_status='provisional')
 put(R/'summary.json',result);print(result['main']);print('withdrawn',len(restricted),'lengths',lengths)
if __name__=='__main__':combine()
