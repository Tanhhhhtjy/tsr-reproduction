"""Read-only arithmetic. Conditional envelope for the *last* scalar rounding only."""
from pathlib import Path
import sys,itertools,math,struct
from decimal import Decimal,localcontext
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
s=local('checks/stats.json')
assert s['pins']['rows']==hfile(R/'checks/scored-rows.json')
assert s['pins']['raw']==hfile(R/'raw/read.json')
rows=local('checks/scored-rows.json')
logits={r['id']:r['digit_logits'] for r in local('raw/read.json')['rows']}
provenance=local('private/ties.json')
D=Decimal
def asbits(x):return struct.unpack('>I',struct.pack('>f',x))[0]
def tofloat(v):return struct.unpack('>f',struct.pack('>I',v<<16))[0]
def adjacent(x):
 b=asbits(x);assert b%65536==0
 if x==0:return -D(tofloat(1)),D(tofloat(1))
 u=b>>16
 a=sorted([D(tofloat(u+1)),D(tofloat(u-1))])
 assert a[0]<D(x)<a[1]
 return a
def calculate(e):
 return sum(j*k for j,k in enumerate(e,1))/sum(e)
def envelope(u):
 x=[D(k) for k in u]
 ex=[k.exp() for k in x]
 rg=[[((w+D(k))/2).exp() for w in adjacent(k)] for k in u]
 bounds=[calculate(t) for t in itertools.product(*rg)]
 center=calculate(ex)
 assert min(bounds)<=center<=max(bounds)
 # Independent alternative: threshold corners. For extrema, all digits on each
 # side of the resulting score take opposite endpoints.
 check=[calculate([two[flag if i<cut else 1-flag] for i,two in enumerate(rg)]) for cut in range(6) for flag in (0,1)]
 assert min(check)==min(bounds) and max(check)==max(bounds)
 return (min(bounds),center,max(bounds))
def best(score,base):
 win=sum(x>y for x,y in zip(score,base))
 lose=sum(x<y for x,y in zip(score,base))
 x=Fraction(sum(math.comb(win+lose,z) for z in range(win,win+lose+1)),2**(win+lose))
 return dict(gain=win,loss=lose,net=win-lose,min_single_p=float(x))
def run():
 grid_ok=all(asbits(x)%65536==0 and x==float(struct.unpack('>f',struct.pack('>f',x))[0]) for a in logits.values() for x in a)
 results=dict(grid_ok=grid_ok,digits=len(logits)*5,script=hfile(Path(__file__)),plan=hfile(A/'ROUNDING.md'),input=hfile(R/'raw/read.json'),old=hfile(R/'checks/scored-rows.json'),precision=70)
 if not grid_ok:return results
 m={(r['root'],r['key']):envelope(logits[r['id']]) for r in provenance if r['part']=='old'}
 data=[];equal=Counter();errors=[];strict_gaps=[]
 for r in rows:
  if r['role']!='old':continue
  y=r['g'];i=r['i']
  selection=[];ambiguous=False
  if r['run']:
   arr=[m[i,k] for k in r['key']]
   indices=sorted(range(len(arr)),key=lambda j:-arr[j][1])
   w=indices[0];assert w==r['pick']
   gaps=arr[w][1]-arr[indices[1]][1];strict_gaps.append(gaps)
   for t,u in zip(r['scores'],arr):errors.append(abs(D(t)-u[1]))
   low=max(t[0] for t in arr)
   selection=[j for j,t in enumerate(arr) if t[2]>=low]
   assert w in selection
   ambiguous=len(selection)>1
   for digits in [2,3,4]:
    def tail(j):
     z=logits[next(n['id'] for n in provenance if n['root']==i and n['key']==r['key'][j])]
     return tuple(v-z[-1] for v in z[-digits:-1])
    equal[digits]+=tail(w)==tail(indices[1])
   tagset={y[j] for j in selection}
  else:
   tagset=set(y);assert len(tagset)==1
  data.append(dict(i=i,all5=r['all5'],prior=r['prior']=='Y',shortest=r['outcome']['shortest']=='Y',now=r['outcome']['J1']=='Y',possible=selection,ambiguous=ambiguous,uncertain_success='Y' in tagset and len(tagset)>1,upper='Y' in tagset,lower=tagset=={'Y'}))
 assert len(errors)==451 and max(errors)<D('1e-12') and min(strict_gaps)>0
 subset={}
 for k,z in [('old',data),('all5',[x for x in data if x['all5']])]:
  hi=[x['upper'] for x in z]
  subset[k]=dict(n=len(z),rank_overlaps=sum(x['ambiguous'] for x in z),possible_count_change=sum(x['uncertain_success'] for x in z),best_vs_first=best(hi,[x['prior'] for x in z]),best_vs_shortest=best(hi,[x['shortest'] for x in z]),bounds=[sum(x[key] for x in z) for key in ['lower','now','upper']])
 results.update(n=451,comparisons=len(strict_gaps),max_float_error=str(max(errors)),min_top_gap=str(min(strict_gaps)),top_two_same_tail=equal,stats=subset,
  rows=write('checks/rounding-rows.json',data),corner_count=32,confirm_corners=12,independent_high_precision_choice_agreement=True)
 return results
with localcontext() as ctx:
 ctx.prec=70;s=run()
 write('checks/rounding.json',s)
 print(canon(s))

