"""Post-hoc exact finite-census sensitivity and a 2x2 manipulation, no new predictions."""
import sys,itertools,statistics,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def describe(u):
 # 2x2, same candidates within topic. Numerators of marginal effects /2.
 a,b,c,d=[u[k]['n'] for k in ('AA','AB','BA','BB')]
 q=a+b-c-d;h=a+c-b-d;cross=a-b-c+d
 assert q+h==2*(a-d) and h-q==2*(c-b)
 # Orientation of a positive sign points A in each world.
 actual=[int(a>0),int(d<0)];bad=[int(b>0),int(c<0)]
 p=collections.Counter()
 for z,w in ((a,b),(c,d)):
  if z>0>w:p['copies']+=1
  elif z<0<w:p['reverses']+=1
  elif z==0 or w==0:p['tied']+=1
  else:p['constant']+=1
 return dict(q=q,h=h,interaction=cross,nohint_delta=2*(u['A0']['n']-u['B0']['n']),both_correct=actual,both_wrong=bad,k=p)
def ranges(items):
 # For m good hints, attainable hit extremes allow arbitrary dependence on difficulty.
 N=len(items)*2;deltas=[];baseline=0;count=collections.Counter()
 for e in items:
  count.update(e['k'])
  for a,b in zip(e['both_correct'],e['both_wrong']):
   baseline+=b;deltas.append(a-b)
 order=sorted(deltas)
 curve=[];dp=[{0}]
 for a,b in zip([x for e in items for x in e['both_correct']],[x for e in items for x in e['both_wrong']]):
  tmp=[set() for _ in range(len(dp)+1)]
  for j,o in enumerate(dp):
   tmp[j]|={x+b for x in o};tmp[j+1]|={x+a for x in o}
  dp=tmp
 for m in range(N+1):
  v={'n_correct_hints':m,'min':baseline+sum(order[:m]),'max':baseline+sum(order[N-m:]),'uniform_expectation':baseline+m*sum(order)/N}
  assert (v['min'],v['max'])==(min(dp[m]),max(dp[m]))
  curve.append(v)
 scale=65536*24
 stats={k:dict(pos=sum(x[k]>0 for x in items),negative=sum(x[k]<0 for x in items),median_abs=statistics.median(abs(x[k]) for x in items)/scale,mean=statistics.mean(x[k] for x in items)/scale) for k in ('q','h','interaction','nohint_delta')}
 return dict(n=N,transition=count,grid=curve,raw_effects=stats,hint_bigger=sum(abs(t['h'])>abs(t['q']) for t in items),equal_magnitude=sum(abs(t['h'])==abs(t['q']) for t in items))
def main():
 z=read(R/'rows.json');q=read(R/'summary.json')
 assert read(R/'checks/independent.json')['passed'] and hfile(R/'rows.json')==q['rows']
 per={i:describe(v) for i,v in z.items()};out={}
 for k,gr in q['content'].items():
  families={'all':('add','remain','update','qualify'),'arithmetic':('add','remain'),'rules':('update','qualify')}.get(k,(k,))
  ss=ranges([v for i,v in per.items() if i.split('-')[0] in families])
  curve=ss['grid'];t=gr['counts'];neutral=t['neutral_right']
  assert curve[-1]['min']==t['right_hint_right'] and curve[0]['min']==t['wrong_hint_right'] and ss['transition']['copies']==t['follow']
  assert 2*(curve[len(curve)//2]['uniform_expectation']-neutral)==t['balanced_minus_direct_twice']
  ss.update(unassisted=neutral,strict_net_gain_first={m:next((a['n_correct_hints'] for a in curve if a[m]>neutral),None) for m in ('min','max','uniform_expectation')})
  out[k]=ss
  if k in ('all','arithmetic','rules'): print(k,ss['transition'],ss['strict_net_gain_first'],ss['hint_bigger'],ss['equal_magnitude'],curve[len(curve)//2])
 write(R/'checks/sensitivity.json',dict(posthoc=True,inputs=hfile(R/'rows.json'),script=hfile(__file__),report=out,units_effect=1/(65536*24),effects=per))
if __name__=='__main__':main()
