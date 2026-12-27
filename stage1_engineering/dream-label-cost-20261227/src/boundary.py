import sys,pathlib,math,collections,numpy as np,itertools
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
bound(A/'BOUNDARY.md','37237690cdc7aadeeed1ff577e1e1d86b855fa0b088324581ac44847921a27fc')
s=read('summary.json');verified=read('checks/independent.json');assert verified['verified']and verified['summary']==sha('summary.json')
assert s['rows']==sha('checks/rows.json')
book=read('checks/rows.json')
def interval(rows,a,b):
 # Lower and upper each carry the SAME preference on the two sides of a comparison.
 vals=collections.defaultdict(list)
 signs={'lo':[],'hi':[]}
 for r in rows:
  m=r[a];n=r[b];t=r['sign']
  plus=math.log1p(math.exp(-n))-math.log1p(math.exp(-m))
  minus=plus+n-m
  vals['old_label'].append(plus)
  if t:
   vals['H'if t==1 else'R'].append(plus if t>0 else minus)
  else:
   vals['uncertain_lo'].append(min(plus,minus))
   vals['uncertain_hi'].append(max(plus,minus))
  for name in signs:
   signs[name].append(t or(1 if (m<n)==(name=='lo')else-1))
 out={key:math.fsum(seq)/len(rows)for key,seq in vals.items()}
 for name,ordering in signs.items():
  out[name]=out['H']+out['R']+out['uncertain_'+name]
  y=np.array(ordering)
  old=np.array([r[a]for r in rows]);young=np.array([r[b]for r in rows])
  diff=lambda v:np.log(2)-np.logaddexp(0,-v*y).mean()
  close(diff(old)-diff(young),out[name])
  # Independent interval formula: a constant plus signed ambiguous terms.
  u=np.array([r['sign']for r in rows])
  d=old-young
  const=np.logaddexp(0,young).mean()-np.logaddexp(0,old).mean()+d.mean()/2+(d*u).mean()/2
  bound=np.mean(abs(d)*(u==0))/2
  close(float(const+(1 if name=='hi'else-1)*bound),out[name])
  out[name+'_H_lines_for_unknown']=[r['line']for r,v in zip(rows,ordering)if not r['sign'] and v==1]
 return out
result={}
for g,flag in [('all',None),('M0',True),('M1',False)]:
 rows=[v['v']for v in book.values()if flag==None or flag==v['v']['old']]
 result[g]={a+'_minus_'+b:interval(rows,a,b)for a,b in [('full','live'),('full','body'),('live','body')]}
 q=result[g]['full_minus_live']
 close(q['old_label'],s['means'][g]['full']['sign']['nominal']-s['means'][g]['live']['sign']['nominal'])
 print(g,[(k,round(v,5))for k,v in q.items()if isinstance(v,float)])
t=s['means']['all']['full']['sign'];worst=[book[str(c)]['v']for c in t['adverse_order'][:t['min_certs']]]
subset=dict(min_certs=len(worst),M0=sum(x['old']for x in worst),R_wins=sum(x['sign']==-1 for x in worst),clear_R=sum(x['clear']==-1 for x in worst),sole_R=sum(x['single_confirmed']==-1 for x in worst),cap13=sum(abs(v['full'])for v in worst[:-1]),cost=sum(abs(v['full'])for v in worst))
save('checks/paired-boundaries.json',dict(results=result,group=subset,decision=sha(A/'BOUNDARY.md'),program=sha('src/boundary.py')))
print(subset)
